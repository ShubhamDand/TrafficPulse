"""Desktop demo for comparing TrafficPulse routes and batch runtimes."""

import queue
import threading
import tkinter as tk
from tkinter import ttk

from trafficpulse import (
    DEFAULT_WINDOW, DESTINATION, HEIGHT, ORIGIN, WIDTH, WORKERS,
    benchmark, build_network, evaluate, load_profiles, route,
)

BG, PANEL, MAP = "#0c1420", "#142233", "#101c2b"
TEXT, MUTED = "#ecf4fb", "#a1b6c9"
BLUE, AMBER = "#62d5ff", "#ffbd73"


def node_label(node):
    return f"{chr(65 + node[1])}{node[0] + 1}"


class TrafficPulse:
    def __init__(self, root):
        self.root = root
        self.profiles = load_profiles()
        self.nodes = {node_label((x, y)): (x, y) for y in range(HEIGHT) for x in range(WIDTH)}
        self.origin = tk.StringVar(value=node_label(ORIGIN))
        self.destination = tk.StringVar(value=node_label(DESTINATION))
        self.profile = tk.StringVar(value=DEFAULT_WINDOW)
        self.departure = tk.IntVar(value=0)
        self.summary = tk.StringVar()
        self.performance = tk.StringVar(value=f"Compare 8,192 queries using {WORKERS} processes.")
        self.results = queue.Queue()
        self.paths = ()
        self.selection = "origin"
        self.make_layout()
        self.update_route()

    def label(self, parent, text="", *, variable=None, color=TEXT, size=11, bold=False, bg=PANEL):
        return tk.Label(parent, text=text, textvariable=variable, fg=color, bg=bg,
                        font=("Segoe UI", size, "bold" if bold else "normal"), justify="left")

    def make_layout(self):
        root = self.root
        root.title("TrafficPulse")
        root.geometry("1170x740")
        root.minsize(1020, 700)
        root.configure(bg=BG)
        header = tk.Frame(root, bg=BG)
        header.pack(fill="x", padx=24, pady=(16, 12))
        self.label(header, "TrafficPulse", size=25, bold=True, color=BLUE, bg=BG).pack(side="left")
        self.label(header, "Signal-aware routing simulator", bg=BG, color=MUTED).pack(side="left", padx=18)
        body = tk.Frame(root, bg=BG)
        body.pack(expand=True, fill="both", padx=24, pady=(0, 20))
        control = tk.Frame(body, bg=PANEL, padx=16, pady=14, width=335)
        control.pack(side="right", fill="y", padx=(14, 0))
        control.pack_propagate(False)
        map_panel = tk.Frame(body, bg=MAP)
        map_panel.pack(side="left", expand=True, fill="both")
        map_head = tk.Frame(map_panel, bg=MAP)
        map_head.pack(fill="x", padx=16, pady=(10, 2))
        self.label(map_head, "Synthetic road network", size=13, bold=True, bg=MAP).pack(side="left")
        self.label(map_head, "Click origin, then destination · ▪ traffic signal", color=MUTED, size=9,
                   bg=MAP).pack(side="right")
        self.canvas = tk.Canvas(map_panel, bg=MAP, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _: self.draw_map())
        self.canvas.bind("<Button-1>", self.select_node)
        legend = tk.Frame(map_panel, bg=MAP)
        legend.pack(fill="x", padx=16, pady=(0, 12))
        for name, color in (("Low load", "#38a478"), ("Busy", "#ca9b51"),
                            ("High load", "#d15e62"), ("Baseline route", AMBER),
                            ("Signal-aware route", BLUE)):
            self.label(legend, f"● {name}", color=color, bg=MAP, size=9).pack(side="left", padx=(0, 10))

        self.label(control, "Trip setup", size=15, bold=True).pack(anchor="w", pady=(0, 8))
        locations = tk.Frame(control, bg=PANEL)
        locations.pack(fill="x")
        for label, variable in (("Origin", self.origin), ("Destination", self.destination)):
            group = tk.Frame(locations, bg=PANEL)
            group.pack(side="left", padx=(0, 18))
            self.label(group, label, color=MUTED).pack(anchor="w")
            box = ttk.Combobox(group, textvariable=variable, values=tuple(self.nodes),
                               state="readonly", width=9)
            box.pack(anchor="w")
            box.bind("<<ComboboxSelected>>", lambda _: self.update_route())
        self.label(control, "Pune demand window", color=MUTED).pack(anchor="w", pady=(10, 1))
        profile = ttk.Combobox(control, textvariable=self.profile, values=tuple(self.profiles),
                               state="readonly", width=18)
        profile.pack(anchor="w")
        profile.bind("<<ComboboxSelected>>", lambda _: self.update_route())
        self.label(control, "Alankar Chowk · a2 · 11 Jan 2023", size=9, color=MUTED).pack(anchor="w")
        self.label(control, "Departure offset (seconds)", color=MUTED).pack(anchor="w", pady=(8, 0))
        tk.Scale(control, from_=0, to=180, orient="horizontal", variable=self.departure,
                 command=lambda _: self.update_route(), bg=PANEL, fg=TEXT, highlightthickness=0,
                 troughcolor=MAP, activebackground=BLUE).pack(fill="x")

        ttk.Separator(control).pack(fill="x", pady=8)
        self.label(control, "Estimated trip time", size=15, bold=True).pack(anchor="w")
        self.label(control, variable=self.summary, size=11).pack(anchor="w", pady=(3, 0))
        ttk.Separator(control).pack(fill="x", pady=9)
        self.label(control, "Batch calculation time", size=15, bold=True).pack(anchor="w")
        self.performance_label = self.label(control, variable=self.performance, size=10, color=MUTED)
        self.performance_label.configure(wraplength=292, anchor="w")
        self.performance_label.pack(fill="x", pady=4)
        self.button = ttk.Button(control, text="Run parallel benchmark", command=self.start_benchmark)
        self.button.pack(anchor="w")

    def update_route(self):
        self.roads = build_network(self.profiles[self.profile.get()])
        start, end = self.nodes[self.origin.get()], self.nodes[self.destination.get()]
        departure = self.departure.get()
        if start == end:
            self.paths = ()
            self.summary.set("Choose a different destination.")
            if self.button.instate(["!disabled"]):
                self.button.state(["disabled"])
        else:
            if not getattr(self, "benchmark_running", False):
                self.button.state(["!disabled"])
            self.paths = tuple(route(self.roads, start, end, departure, use_signals)
                               for use_signals in (False, True))
            baseline, improved = [evaluate(self.roads, path, departure) for path in self.paths]
            old, new = sum(baseline[:2]), sum(improved[:2])
            self.summary.set(
                f"Baseline       {old:.1f} s  ·  {baseline[1]:.1f} s at signals\n"
                f"Signal-aware   {new:.1f} s  ·  {improved[1]:.1f} s at signals\n"
                f"Time saved      {old - new:.1f} s  ({100 * (old - new) / old:.1f}%)")
        self.draw_map()

    def xy(self, node):
        x, y = node
        return (44 + x * (self.canvas.winfo_width() - 88) / (WIDTH - 1),
                34 + y * (self.canvas.winfo_height() - 68) / (HEIGHT - 1))

    def select_node(self, event):
        def distance(node):
            x, y = self.xy(node)
            return (x - event.x) ** 2 + (y - event.y) ** 2

        node = min(self.nodes.values(), key=distance)
        if distance(node) <= 20 ** 2:
            variable = self.origin if self.selection == "origin" else self.destination
            variable.set(node_label(node))
            self.selection = "destination" if self.selection == "origin" else "origin"
            self.update_route()

    def draw_map(self):
        if not hasattr(self, "roads"):
            return
        c = self.canvas
        c.delete("all")
        for node, roads in self.roads.items():
            for road in roads:
                if road.destination < node:
                    continue
                reverse = next(r for r in self.roads[road.destination] if r.destination == node)
                load = max(road.load, reverse.load)
                color = "#d15e62" if load >= 0.76 else "#ca9b51" if load >= 0.5 else "#38a478"
                c.create_line(*self.xy(node), *self.xy(road.destination), fill=color, width=3)
        if self.paths:
            for path, color, width, dash in zip(self.paths, (AMBER, BLUE), (8, 4), ((5, 4), ())):
                points = [coordinate for node in path for coordinate in self.xy(node)]
                c.create_line(*points, fill=color, width=width, dash=dash, joinstyle="round")
        for name, node in self.nodes.items():
            x, y = self.xy(node)
            endpoint = name in (self.origin.get(), self.destination.get())
            radius = 7 if endpoint else 4
            c.create_oval(x-radius, y-radius, x+radius, y+radius,
                          fill=BLUE if endpoint else "#8096a9", outline=MAP)
            c.create_text(x+7, y-12, text=name, fill=TEXT if endpoint else MUTED,
                          font=("Segoe UI", 8), anchor="w")
            nx, ny = node
            if (ny == 3 and 0 < nx < WIDTH - 1) or (nx % 3 == 0 and ny % 3 == 1):
                c.create_rectangle(x-2, y+7, x+2, y+12, fill=AMBER, outline="")

    def start_benchmark(self):
        self.benchmark_running = True
        self.button.state(["disabled"])
        self.performance.set("Calculating 8,192 routes in each mode…")
        args = (self.roads, self.nodes[self.origin.get()], self.nodes[self.destination.get()],
                self.departure.get(), 8192, WORKERS)
        self.benchmark_trip = (f"{self.origin.get()} → {self.destination.get()} · "
                               f"{self.profile.get()} + {self.departure.get()} s")

        def work():
            try:
                self.results.put(benchmark(*args))
            except Exception as error:
                self.results.put(error)

        threading.Thread(target=work, daemon=True).start()
        self.root.after(100, self.show_benchmark)

    def show_benchmark(self):
        try:
            result = self.results.get_nowait()
        except queue.Empty:
            self.root.after(100, self.show_benchmark)
            return
        self.benchmark_running = False
        if self.origin.get() != self.destination.get():
            self.button.state(["!disabled"])
        if isinstance(result, Exception):
            self.performance.set(f"Benchmark failed. {result}")
            return
        sequential, parallel, digest = result
        self.performance.set(
            f"Sequential {sequential:.3f} s  ·  Parallel {parallel:.3f} s\n"
            f"{sequential / parallel:.2f}× speedup  ·  {WORKERS} processes\n"
            f"8,192 routes and ETAs match  ·  {digest}\n"
            f"{self.benchmark_trip}")


def run():
    root = tk.Tk()
    TrafficPulse(root)
    root.mainloop()
