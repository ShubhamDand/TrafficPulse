"""Build the local Pune routing graph from Geofabrik's Western Zone PBF."""
from pathlib import Path
import osmium
import osmnx as ox
import json, gzip

source = 'results/west.osm.pbf'
xml = Path('results/pune.osm')
roads = 'motorway trunk primary secondary tertiary residential unclassified living_street motorway_link trunk_link primary_link secondary_link tertiary_link'.split()
nodes = set()
with osmium.SimpleWriter(str(xml), overwrite=True) as out:
    for node in osmium.FileProcessor(source, osmium.osm.NODE):
        if 18.45 <= node.location.lat <= 18.62 and 73.76 <= node.location.lon <= 73.99:
            nodes.add(node.id)
            out.add_node(node)
    print(len(nodes), 'nodes', flush=True)
    ways = osmium.FileProcessor(source, osmium.osm.WAY)
    ways.with_filter(osmium.filter.TagFilter(*[('highway',r) for r in roads]))
    for way in ways:
        if way.nodes[0].ref in nodes and all(n.ref in nodes for n in way.nodes):
            if all(way.tags.get(k) not in ('private','no') for k in ('access','motorcar','motor_vehicle','vehicle')):
                out.add_way(way)

used = set()
for way in osmium.FileProcessor(str(xml), osmium.osm.WAY):
    used.update(node.ref for node in way.nodes)
reduced = 'results/roads.osm'
with osmium.SimpleWriter(reduced, overwrite=True) as out:
    for item in osmium.FileProcessor(str(xml)):
        if item.is_way() or item.id in used:
            out.add(item)
graph = ox.graph_from_xml(reduced, simplify=False)
graph = ox.simplification.simplify_graph(graph, node_attrs_include=['highway'])
data = {str(i):[n['y'],n['x'],n.get('highway')=='traffic_signals'] for i,n in graph.nodes(data=True)}
edges = []
for u,v,e in graph.edges(data=True):
    geometry = [[round(y,6),round(x,6)] for x,y in e['geometry'].coords] if 'geometry' in e else []
    edges.append([u,v,round(e['length'],2),geometry,str(e.get('name',''))])
with gzip.open('config/pune.json.gz','wt',encoding='utf8') as f:
    json.dump([data,edges],f,separators=(',',':'))
print(len(data),len(edges),sum(n[2] for n in data.values()))
