import json
import math
from tempfile import TemporaryDirectory
import unittest
from pathlib import Path

from ugraph import UGraphDecoder, UGraphEncoder
from usage.create_state_network_example import create_example_state_railway_network
from usage.state_network import StateNetwork


class TestUgraphSerializer(unittest.TestCase):

    def setUp(self) -> None:
        # delete the file if it exists
        for path in (Path("test_serialisation.json"), Path(f"{StateNetwork.__name__}.json")):
            if path.exists():
                path.unlink()

    def tearDown(self) -> None:
        self.setUp()

    def test_full_cycle(self) -> None:
        graph = create_example_state_railway_network()

        with open("test_serialisation.json", "w") as f:
            json.dump(graph, f, cls=UGraphEncoder)

        with open("test_serialisation.json", "r") as f:
            loaded = json.load(f, cls=UGraphDecoder)

        self.assertEqual(graph.l_count, loaded.l_count)
        self.assertEqual(graph.n_count, loaded.n_count)
        self.assertEqual(graph.all_nodes, loaded.all_nodes)
        self.assertEqual(graph.all_links, loaded.all_links)

    def test_full_cycle_with_classmethods(self):
        graph = create_example_state_railway_network()

        graph.write_json(Path(f"{graph.__class__.__name__}.json"))

        loaded = graph.read_json(Path(f"{graph.__class__.__name__}.json"))

        self.assertEqual(graph.l_count, loaded.l_count)
        self.assertEqual(graph.n_count, loaded.n_count)
        self.assertEqual(graph.all_nodes, loaded.all_nodes)
        self.assertEqual(graph.all_links, loaded.all_links)

    def test_native_roundtrip(self):
        graph = create_example_state_railway_network()
        raw = graph.underlying_digraph
        raw.add_edge(*raw.get_edgelist()[0], link=graph.all_links[0])
        raw["limits"] = [float("inf"), -float("inf"), float("nan"), None]
        raw.vs["rank"] = list(range(graph.n_count))
        raw.es["cost"] = list(range(graph.l_count))
        with TemporaryDirectory() as directory:
            path = Path(directory) / "network.msgpack"
            graph.write(path)
            loaded = StateNetwork.read(path)
        self.assertEqual(graph.node_ids, loaded.node_ids)
        self.assertEqual(graph.all_nodes, loaded.all_nodes)
        self.assertEqual(graph.all_links, loaded.all_links)
        self.assertIs(type(loaded.all_nodes[0].node_type), type(graph.all_nodes[0].node_type))
        self.assertIs(type(loaded.all_links[0].link_type), type(graph.all_links[0].link_type))
        restored = loaded.underlying_digraph
        self.assertTrue(restored.is_directed())
        self.assertEqual(raw.get_edgelist(), restored.get_edgelist())
        self.assertEqual(raw.vs["rank"], restored.vs["rank"])
        self.assertEqual(raw.es["cost"], restored.es["cost"])
        pos, neg, nan, absent = restored["limits"]
        self.assertEqual((pos, neg, absent), (math.inf, -math.inf, None))
        self.assertTrue(math.isnan(nan))

    def test_isolate_and_typed_graph_attribute(self):
        from usage.minimal_example import ExampleNetwork, create_example_network
        from ugraph import ThreeDCoordinates

        class TypedNetwork(ExampleNetwork):
            graph_attribute_types = {"locations": list[ThreeDCoordinates]}
            vertex_attribute_types = {"position": list[ThreeDCoordinates]}

        graph = create_example_network()
        graph.delete_links([0])
        graph.underlying_digraph["locations"] = [graph.all_nodes[0].coordinates]
        graph.underlying_digraph.vs["position"] = [node.coordinates for node in graph.all_nodes]
        loaded = TypedNetwork.from_bytes(graph.to_bytes())
        self.assertEqual(loaded.underlying_digraph.vs["position"], graph.underlying_digraph.vs["position"])
        self.assertEqual(loaded.node_ids, graph.node_ids)
        self.assertEqual(loaded.l_count, 0)
        self.assertEqual(loaded.underlying_digraph["locations"], [graph.all_nodes[0].coordinates])

    def test_application_hooks(self):
        from usage.minimal_example import ExampleNetwork, create_example_network

        class Resource:
            def __init__(self, value):
                self.value = value

        class Infrastructure(ExampleNetwork):
            graph_attribute_types = {"resources": dict[str, Resource]}

        graph = create_example_network()
        graph.underlying_digraph["resources"] = {"r": Resource(7)}
        data = graph.to_bytes(enc_hook=lambda resource: resource.value)
        result = Infrastructure.from_bytes(data, dec_hook=lambda cls, value: cls(value))
        self.assertEqual(result.underlying_digraph["resources"]["r"].value, 7)
