"""
VideoForge 3D Computer Science Templates

Data structures and algorithms visualization templates.
"""

from engine.templates.base import Template3D, TemplateParameter, TemplateParameterType, register_template
from engine.scene_ir.models import (
    QualityProfile, GeometryType, MaterialType, LightingPreset,
    CameraType, AnimationOperation, EasingFunction,
    Vector3, Transform, Quaternion, MaterialPreset,
)
from engine.scene_ir.base import SceneBuilder
from engine.scene_ir.geometry import ObjectFactory
from engine.scene_ir.materials import MaterialFactory, EDUCATIONAL_MATERIAL_SETS
from engine.scene_ir.camera import CameraFactory, CameraPreset
from engine.scene_ir.lighting import get_educational_lighting
from engine.scene_ir.animation import AnimationBuilder, AnimationLibrary


class ArrayTemplate(Template3D):
    """Array visualization with indexing and operations."""
    template_id = "array"
    name = "Array"
    description = "Array data structure with element access, insertion, deletion animations"
    category = "data_structures"
    parameters = [
        TemplateParameter("values", TemplateParameterType.ARRAY, "Array values", [1, 2, 3, 4, 5]),
        TemplateParameter("cell_size", TemplateParameterType.FLOAT, "Cell size", 1.0, min_value=0.5, max_value=3.0),
        TemplateParameter("spacing", TemplateParameterType.FLOAT, "Cell spacing", 0.1, min_value=0.0, max_value=1.0),
        TemplateParameter("show_indices", TemplateParameterType.BOOLEAN, "Show indices", True),
        TemplateParameter("highlight_index", TemplateParameterType.INTEGER, "Index to highlight", -1, min_value=-1, max_value=100),
        TemplateParameter("operation", TemplateParameterType.ENUM, "Operation to animate", "none",
                         enum_values=["none", "access", "insert", "delete", "search", "traverse"]),
        TemplateParameter("duration", TemplateParameterType.FLOAT, "Animation duration", 3.0, min_value=1.0, max_value=30.0),
        TemplateParameter("theme", TemplateParameterType.STRING, "Visual theme", "dark_cinematic_education"),
    ]

    def build_scene(self, builder: SceneBuilder) -> SceneBuilder:
        params = self.parameter_values
        values = params.get("values", [1, 2, 3, 4, 5])
        cell_size = params.get("cell_size", 1.0)
        spacing = params.get("spacing", 0.1)
        show_indices = params.get("show_indices", True)
        highlight = params.get("highlight_index", -1)
        operation = params.get("operation", "none")
        duration = params.get("duration", 3.0)
        fps = builder.timeline.fps

        # Create array using Geometry Nodes
        array = ObjectFactory.create_primitive(
            GeometryType.GEOMETRY_NODES,
            object_id="array_1",
            node_group_name="GN_ArrayElements",
            node_group_inputs={
                "Values": [str(v) for v in values],
                "Cell Size": cell_size,
                "Spacing": spacing,
                "Show Indices": show_indices,
                "Highlight Index": highlight,
            }
        )

        theme = params.get("theme", "dark_cinematic_education")
        materials = EDUCATIONAL_MATERIAL_SETS.get(theme, {})
        if "primary" in materials:
            array.material = MaterialFactory.create_from_preset(materials["primary"], "array_mat")

        builder.add_object(array)

        # Animation based on operation
        frames = int(duration * fps)
        if operation == "access" and highlight >= 0:
            track = AnimationBuilder("array_1")
            track.highlight(0, frames, (1, 1, 0, 1))
            builder.add_animation_tracks(track.build_tracks())
        elif operation == "insert":
            track = AnimationBuilder("array_1")
            track.translate(0, frames, Vector3(0, 0, 0), Vector3(1, 0, 0))
            builder.add_animation_tracks(track.build_tracks())
        elif operation == "traverse":
            track = AnimationBuilder("array_1")
            track.fade_in(0, frames)
            builder.add_animation_tracks(track.build_tracks())

        return builder


class LinkedListTemplate(Template3D):
    """Linked list visualization with nodes and pointers."""
    template_id = "linked_list"
    name = "Linked List"
    description = "Singly linked list with node traversal and insertion/deletion"
    category = "data_structures"
    parameters = [
        TemplateParameter("values", TemplateParameterType.ARRAY, "List values", [10, 20, 30, 40]),
        TemplateParameter("node_size", TemplateParameterType.FLOAT, "Node size", 1.0, min_value=0.5, max_value=2.0),
        TemplateParameter("spacing", TemplateParameterType.FLOAT, "Node spacing", 0.5, min_value=0.1, max_value=2.0),
        TemplateParameter("direction", TemplateParameterType.ENUM, "Layout direction", "horizontal",
                         enum_values=["horizontal", "vertical"]),
        TemplateParameter("operation", TemplateParameterType.ENUM, "Operation", "none",
                         enum_values=["none", "insert_head", "insert_tail", "insert_after", "delete", "traverse", "reverse"]),
        TemplateParameter("duration", TemplateParameterType.FLOAT, "Animation duration", 4.0, min_value=1.0, max_value=30.0),
        TemplateParameter("theme", TemplateParameterType.STRING, "Visual theme", "dark_cinematic_education"),
    ]

    def build_scene(self, builder: SceneBuilder) -> SceneBuilder:
        params = self.parameter_values
        values = params.get("values", [10, 20, 30, 40])
        node_size = params.get("node_size", 1.0)
        spacing = params.get("spacing", 0.5)
        operation = params.get("operation", "none")
        duration = params.get("duration", 4.0)
        fps = builder.timeline.fps

        linked_list = ObjectFactory.create_primitive(
            GeometryType.GEOMETRY_NODES,
            object_id="linked_list_1",
            node_group_name="GN_LinkedList",
            node_group_inputs={
                "Values": [str(v) for v in values],
                "Cell Size": node_size,
                "Direction": params.get("direction", "horizontal"),
            }
        )

        theme = params.get("theme", "dark_cinematic_education")
        materials = EDUCATIONAL_MATERIAL_SETS.get(theme, {})
        if "primary" in materials:
            linked_list.material = MaterialFactory.create_from_preset(materials["primary"], "ll_mat")

        builder.add_object(linked_list)

        frames = int(duration * fps)
        if operation == "traverse":
            tracks = AnimationBuilder("linked_list_1").fade_in(0, frames).build_tracks()
            builder.add_animation_tracks(tracks)

        return builder


class BinaryTreeTemplate(Template3D):
    """Binary tree visualization with traversal animations."""
    template_id = "binary_tree"
    name = "Binary Tree"
    description = "Binary tree with insertion, deletion, traversal animations"
    category = "data_structures"
    parameters = [
        TemplateParameter("values", TemplateParameterType.ARRAY, "Tree values (level order)", [50, 30, 70, 20, 40, 60, 80]),
        TemplateParameter("node_radius", TemplateParameterType.FLOAT, "Node radius", 0.4, min_value=0.2, max_value=1.0),
        TemplateParameter("node_spacing", TemplateParameterType.FLOAT, "Horizontal spacing", 1.5, min_value=0.5, max_value=5.0),
        TemplateParameter("level_spacing", TemplateParameterType.FLOAT, "Vertical level spacing", 2.0, min_value=1.0, max_value=5.0),
        TemplateParameter("layout", TemplateParameterType.ENUM, "Tree layout", "layered",
                         enum_values=["layered", "radial", "force"]),
        TemplateParameter("operation", TemplateParameterType.ENUM, "Operation", "none",
                         enum_values=["none", "insert", "delete", "search", "inorder", "preorder", "postorder", "levelorder"]),
        TemplateParameter("target_value", TemplateParameterType.INTEGER, "Target value for search", 40),
        TemplateParameter("duration", TemplateParameterType.FLOAT, "Animation duration", 5.0, min_value=1.0, max_value=30.0),
        TemplateParameter("theme", TemplateParameterType.STRING, "Visual theme", "dark_cinematic_education"),
    ]

    def build_scene(self, builder: SceneBuilder) -> SceneBuilder:
        params = self.parameter_values
        values = params.get("values", [50, 30, 70, 20, 40, 60, 80])
        duration = params.get("duration", 5.0)
        fps = builder.timeline.fps

        # Build tree nodes
        tree = ObjectFactory.create_primitive(
            GeometryType.GEOMETRY_NODES,
            object_id="tree_1",
            node_group_name="GN_TreeNodes",
            node_group_inputs={
                "Node Data": values,
                "Layout": params.get("layout", "layered"),
                "Node Spacing": params.get("node_spacing", 1.5),
                "Level Spacing": params.get("level_spacing", 2.0),
            }
        )

        # Connections
        connections = ObjectFactory.create_primitive(
            GeometryType.GEOMETRY_NODES,
            object_id="tree_connections_1",
            node_group_name="GN_TreeConnections",
            node_group_inputs={
                "Thickness": 0.04,
                "Style": "Curved",
            }
        )

        theme = params.get("theme", "dark_cinematic_education")
        materials = EDUCATIONAL_MATERIAL_SETS.get(theme, {})
        if "primary" in materials:
            tree.material = MaterialFactory.create_from_preset(materials["primary"], "tree_mat")
        if "accent" in materials:
            connections.material = MaterialFactory.create_from_preset(materials["accent"], "conn_mat")

        builder.add_object(tree)
        builder.add_object(connections)

        frames = int(duration * fps)
        operation = params.get("operation", "none")
        if operation in ["inorder", "preorder", "postorder", "levelorder"]:
            tracks = AnimationBuilder("tree_1").fade_in(0, frames).build_tracks()
            builder.add_animation_tracks(tracks)

        return builder


class GraphTemplate(Template3D):
    """Graph visualization with BFS/DFS traversal."""
    template_id = "graph"
    name = "Graph"
    description = "Graph with nodes, edges, and traversal algorithms"
    category = "data_structures"
    parameters = [
        TemplateParameter("nodes", TemplateParameterType.ARRAY, "Node labels", ["A", "B", "C", "D", "E"]),
        TemplateParameter("edges", TemplateParameterType.ARRAY, "Edges as [from, to]", [[0, 1], [0, 2], [1, 3], [2, 4], [3, 4]]),
        TemplateParameter("directed", TemplateParameterType.BOOLEAN, "Directed graph", False),
        TemplateParameter("weighted", TemplateParameterType.BOOLEAN, "Weighted edges", False),
        TemplateParameter("weights", TemplateParameterType.ARRAY, "Edge weights", []),
        TemplateParameter("layout", TemplateParameterType.ENUM, "Layout algorithm", "force",
                         enum_values=["force", "circular", "hierarchical"]),
        TemplateParameter("node_size", TemplateParameterType.FLOAT, "Node radius", 0.3, min_value=0.1, max_value=1.0),
        TemplateParameter("edge_thickness", TemplateParameterType.FLOAT, "Edge thickness", 0.05, min_value=0.01, max_value=0.2),
        TemplateParameter("operation", TemplateParameterType.ENUM, "Algorithm", "none",
                         enum_values=["none", "bfs", "dfs", "dijkstra", "shortest_path"]),
        TemplateParameter("start_node", TemplateParameterType.INTEGER, "Start node index", 0),
        TemplateParameter("target_node", TemplateParameterType.INTEGER, "Target node index", 4),
        TemplateParameter("duration", TemplateParameterType.FLOAT, "Animation duration", 6.0, min_value=2.0, max_value=30.0),
        TemplateParameter("theme", TemplateParameterType.STRING, "Visual theme", "dark_cinematic_education"),
    ]

    def build_scene(self, builder: SceneBuilder) -> SceneBuilder:
        params = self.parameter_values
        duration = params.get("duration", 6.0)
        fps = builder.timeline.fps

        graph = ObjectFactory.create_primitive(
            GeometryType.GEOMETRY_NODES,
            object_id="graph_1",
            node_group_name="GN_GraphNodes",
            node_group_inputs={
                "Node Positions": [],  # Will be computed
                "Node Radius": params.get("node_size", 0.3),
                "Node Style": "Sphere",
            }
        )

        edges = ObjectFactory.create_primitive(
            GeometryType.GEOMETRY_NODES,
            object_id="graph_edges_1",
            node_group_name="GN_GraphEdges",
            node_group_inputs={
                "Thickness": params.get("edge_thickness", 0.05),
                "Curved": True,
                "Curve Factor": 0.3,
            }
        )

        theme = params.get("theme", "dark_cinematic_education")
        materials = EDUCATIONAL_MATERIAL_SETS.get(theme, {})
        if "primary" in materials:
            graph.material = MaterialFactory.create_from_preset(materials["primary"], "graph_node_mat")
        if "accent" in materials:
            edges.material = MaterialFactory.create_from_preset(materials["accent"], "graph_edge_mat")

        builder.add_object(graph)
        builder.add_object(edges)

        frames = int(duration * fps)
        operation = params.get("operation", "none")
        if operation in ["bfs", "dfs"]:
            tracks = AnimationBuilder("graph_1").fade_in(0, frames).build_tracks()
            builder.add_animation_tracks(tracks)

        return builder


class StackTemplate(Template3D):
    """Stack visualization with push/pop operations."""
    template_id = "stack"
    name = "Stack"
    description = "Stack data structure with push, pop, peek operations"
    category = "data_structures"
    parameters = [
        TemplateParameter("values", TemplateParameterType.ARRAY, "Initial stack values", [1, 2, 3]),
        TemplateParameter("cell_size", TemplateParameterType.FLOAT, "Cell size", 1.0, min_value=0.5, max_value=2.0),
        TemplateParameter("direction", TemplateParameterType.ENUM, "Stack direction", "up",
                         enum_values=["up", "down", "left", "right"]),
        TemplateParameter("operation", TemplateParameterType.ENUM, "Operation", "none",
                         enum_values=["none", "push", "pop", "peek", "traverse"]),
        TemplateParameter("push_value", TemplateParameterType.INTEGER, "Value to push", 4),
        TemplateParameter("duration", TemplateParameterType.FLOAT, "Animation duration", 3.0, min_value=1.0, max_value=30.0),
        TemplateParameter("theme", TemplateParameterType.STRING, "Visual theme", "dark_cinematic_education"),
    ]

    def build_scene(self, builder: SceneBuilder) -> SceneBuilder:
        params = self.parameter_values
        values = params.get("values", [1, 2, 3])
        operation = params.get("operation", "none")
        duration = params.get("duration", 3.0)
        fps = builder.timeline.fps

        stack = ObjectFactory.create_primitive(
            GeometryType.GEOMETRY_NODES,
            object_id="stack_1",
            node_group_name="GN_StackElements",
            node_group_inputs={
                "Values": [str(v) for v in values],
                "Cell Size": params.get("cell_size", 1.0),
                "Direction": params.get("direction", "up"),
            }
        )

        theme = params.get("theme", "dark_cinematic_education")
        materials = EDUCATIONAL_MATERIAL_SETS.get(theme, {})
        if "primary" in materials:
            stack.material = MaterialFactory.create_from_preset(materials["primary"], "stack_mat")

        builder.add_object(stack)

        frames = int(duration * fps)
        if operation == "push":
            tracks = AnimationBuilder("stack_1").translate(0, frames, Vector3(0, -1, 0), Vector3(0, 0, 0)).build_tracks()
            builder.add_animation_tracks(tracks)
        elif operation == "pop":
            tracks = AnimationBuilder("stack_1").translate(0, frames, Vector3(0, 0, 0), Vector3(0, 1, 0)).build_tracks()
            builder.add_animation_tracks(tracks)

        return builder


class QueueTemplate(Template3D):
    """Queue visualization with enqueue/dequeue operations."""
    template_id = "queue"
    name = "Queue"
    description = "Queue data structure with enqueue, dequeue operations"
    category = "data_structures"
    parameters = [
        TemplateParameter("values", TemplateParameterType.ARRAY, "Initial queue values", [1, 2, 3]),
        TemplateParameter("cell_size", TemplateParameterType.FLOAT, "Cell size", 1.0, min_value=0.5, max_value=2.0),
        TemplateParameter("direction", TemplateParameterType.ENUM, "Queue direction", "horizontal",
                         enum_values=["horizontal", "vertical"]),
        TemplateParameter("operation", TemplateParameterType.ENUM, "Operation", "none",
                         enum_values=["none", "enqueue", "dequeue", "peek", "traverse"]),
        TemplateParameter("enqueue_value", TemplateParameterType.INTEGER, "Value to enqueue", 4),
        TemplateParameter("duration", TemplateParameterType.FLOAT, "Animation duration", 3.0, min_value=1.0, max_value=30.0),
        TemplateParameter("theme", TemplateParameterType.STRING, "Visual theme", "dark_cinematic_education"),
    ]

    def build_scene(self, builder: SceneBuilder) -> SceneBuilder:
        params = self.parameter_values
        values = params.get("values", [1, 2, 3])
        operation = params.get("operation", "none")
        duration = params.get("duration", 3.0)
        fps = builder.timeline.fps

        queue = ObjectFactory.create_primitive(
            GeometryType.GEOMETRY_NODES,
            object_id="queue_1",
            node_group_name="GN_QueueElements",
            node_group_inputs={
                "Values": [str(v) for v in values],
                "Cell Size": params.get("cell_size", 1.0),
                "Direction": params.get("direction", "horizontal"),
            }
        )

        theme = params.get("theme", "dark_cinematic_education")
        materials = EDUCATIONAL_MATERIAL_SETS.get(theme, {})
        if "primary" in materials:
            queue.material = MaterialFactory.create_from_preset(materials["primary"], "queue_mat")

        builder.add_object(queue)

        frames = int(duration * fps)
        if operation == "enqueue":
            tracks = AnimationBuilder("queue_1").translate(0, frames, Vector3(-1, 0, 0), Vector3(0, 0, 0)).build_tracks()
            builder.add_animation_tracks(tracks)
        elif operation == "dequeue":
            tracks = AnimationBuilder("queue_1").translate(0, frames, Vector3(0, 0, 0), Vector3(1, 0, 0)).build_tracks()
            builder.add_animation_tracks(tracks)

        return builder


# Register CS templates
register_template(ArrayTemplate)
register_template(LinkedListTemplate)
register_template(BinaryTreeTemplate)
register_template(GraphTemplate)
register_template(StackTemplate)
register_template(QueueTemplate)


__all__ = [
    "ArrayTemplate",
    "LinkedListTemplate",
    "BinaryTreeTemplate",
    "GraphTemplate",
    "StackTemplate",
    "QueueTemplate",
]