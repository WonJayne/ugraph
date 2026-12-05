"""Run with PYTHONPATH=src. Times include reconstruction. Memory is Python-traced peak."""
import gc
import json
import pickle
import statistics
import timeit
import tracemalloc

import igraph
from ugraph import ThreeDCoordinates, UGraphDecoder, UGraphEncoder
from usage.minimal_example import ExampleLink, ExampleLinkType, ExampleNetwork, ExampleNode, ExampleNodeType


def measure(action):
    seconds = statistics.median(timeit.repeat(action, number=1, repeat=3))
    gc.collect()
    tracemalloc.start()
    try:
        action()
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    return round(seconds * 1000, 3), peak


def run(n):
    nodes = [ExampleNode(str(i), ThreeDCoordinates(i, 0, 0), ExampleNodeType.EXAMPLE_NODE, i) for i in range(n)]
    edges = [(i, (i + offset) % n) for i in range(n) for offset in (1, 2)]
    links = [ExampleLink(ExampleLinkType.EXAMPLE_LINK, i + 0.5) for i in range(len(edges))]
    net = ExampleNetwork(igraph.Graph(n, edges, directed=True,
        vertex_attrs={"node": nodes, "name": [v.node_id for v in nodes]}, edge_attrs={"link": links}))
    for name, encode, decode in (
        ("json", lambda: json.dumps(net, cls=UGraphEncoder).encode(), lambda b: json.loads(b, cls=UGraphDecoder)),
        ("pickle", lambda: pickle.dumps(net, protocol=5), pickle.loads),
        ("msgpack", net.to_bytes, ExampleNetwork.from_bytes),
    ):
        payload = encode()
        restored = decode(payload)
        assert restored.all_links == links and restored.all_nodes == nodes
        print(n, name, len(payload), *measure(encode), *measure(lambda: decode(payload)), flush=True)


if __name__ == "__main__":
    print("nodes format bytes encode_ms encode_peak_B decode_ms decode_peak_B")
    for count in (32, 10000):
        run(count)
