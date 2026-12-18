import gzip
import heapq
import json
import math
import os
import subprocess
from functools import lru_cache
from time import perf_counter
import networkx as nx
from .evaluate import ROOT, windows

@lru_cache(maxsize=1)
def network():
    with gzip.open(ROOT/'config/pune.json.gz','rt',encoding='utf8') as stream:
        nodes, edges = json.load(stream)
    graph = nx.DiGraph()
    for key,(lat,lon,signal) in nodes.items():
        graph.add_node(int(key), point=[lat,lon], signal=signal)
    for u,v,length,geometry,name in edges:
        if graph.has_edge(u,v) and graph[u][v]['length'] <= length:
            continue
        a,b = graph.nodes[u]['point'], graph.nodes[v]['point']
        dy,dx = b[0]-a[0], (b[1]-a[1])*.948
        direction = (0 if dx>0 else 1) if abs(dx)>abs(dy) else (3 if dy>0 else 2)
        graph.add_edge(u,v,length=length,shape=geometry or [a,b],direction=direction,name=name)
    return graph

def snap(graph,point):
    lat,lon = map(float,point)
    def distance(node):
        y,x = graph.nodes[node]['point']
        return math.hypot(lat-y,(lon-x)*.948)*111320
    node = min(graph,key=distance)
    if not distance(node)<=350:
        raise ValueError('Choose a point within 350 m of a mapped road junction in Pune.')
    return node

def signal_start(graph, node, edge, end):
    if node == end or not graph.nodes[node]['signal']:
        return None
    approach, point = edge['shape'][-2:]
    vertical = abs(point[0]-approach[0]) > abs(point[1]-approach[1])*.948
    return (node % 70 + (35 if vertical else 0)) % 70


def earliest_path(graph, start, end, departure, seconds):
    """Times include crossing the incoming signal. Earlier arrivals can always go first."""
    times = {start: 0.0}
    parents = {}
    queue = [(0.0, start)]
    while queue:
        elapsed, node = heapq.heappop(queue)
        if elapsed > times[node]:
            continue
        if node == end:
            return reconstruct(parents, end)
        for target, edge in graph[node].items():
            arrival = elapsed + seconds(edge)
            offset = signal_start(graph, target, edge, end)
            if offset is not None:
                phase = (departure + arrival + 70 - offset) % 70
                if phase >= 30:
                    arrival += 70 - phase
            if arrival < times.get(target, math.inf):
                parents[target] = node
                times[target] = arrival
                heapq.heappush(queue, (arrival, target))
    raise nx.NetworkXNoPath


def reconstruct(parents, end):
    path = [end]
    while path[-1] in parents:
        path.append(parents[path[-1]])
    return path[::-1]


def route_pune(data):
    graph = network()
    start,end = [snap(graph,data[k]) for k in ('start','end')]
    if start==end:
        raise ValueError('Both points snap to the same junction. Move one pin farther away.')
    rates = windows()[data['window']]
    hour,minute = map(int,data['clock'].split(':'))
    if not (0<=hour<24 and 0<=minute<60):
        raise ValueError('Choose a valid time.')
    def seconds(edge):
        return edge['length'] * .12 * (1+3*rates[edge['direction']])
    # Penalize previously used links to find distinct corridors.
    started=perf_counter()
    penalties={}
    paths=[]
    for _ in range(10):
        def cost(u,v,edge):
            return seconds(edge)*(1+penalties.get((u,v),0))
        path=nx.bidirectional_dijkstra(graph,start,end,weight=cost)[1]
        if path not in paths:
            paths.append(path)
        for pair in zip(path,path[1:]):
            penalties[pair]=penalties.get(pair,0)+.35
    departure = hour*3600 + minute*60
    earliest = earliest_path(graph, start, end, departure, seconds)
    if earliest not in paths:
        paths.append(earliest)
    batches=[]
    descriptions=[]
    for path in paths:
        coordinates=[graph.nodes[start]['point']]
        segments=[]
        length=0
        for u,v in zip(path,path[1:]):
            edge=graph[u][v]
            coordinates.extend(edge['shape'][1:])
            length+=edge['length']
            phase=signal_start(graph, v, edge, end)
            segments.append([seconds(edge),phase,len(coordinates)-1])
        batches.append(segments)
        descriptions.append(dict(points=coordinates,length=length,segments=segments))
    binary=ROOT/'build'/('route_score.exe' if os.name=='nt' else 'route_score')
    result=subprocess.run([str(binary)],input=json.dumps(dict(paths=batches,departure=hour*3600+minute*60)),
                          text=True,capture_output=True,timeout=20,check=True)
    scores=json.loads(result.stdout)
    for record,score in zip(descriptions,scores):
        record.update(score)
    objective=data.get('objective','total')
    if objective not in ('total','wait'):
        raise ValueError('Unknown routing preference.')
    def rank(route):
        return tuple(round(route[key], 6) for key in (objective, 'total', 'wait'))
    best = min(descriptions, key=rank)
    alternative = min(descriptions[1:], key=rank, default=None)
    return dict(normal=descriptions[0],smart=best,count=len(paths),same=best is descriptions[0],
                alternative=alternative if best is descriptions[0] else None,
                elapsed=perf_counter()-started)

