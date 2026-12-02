"""
VideoForge Scene IR - Geometry Module

Geometry types, parameters, and factory functions for procedural geometry.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
from enum import Enum
import math

from .models import (
    GeometryType,
    GeometryParameters,
    Vector3,
    Quaternion,
    Transform,
    MaterialProperties,
    ObjectProperties,
    generate_id,
    StrictModel,
)


class PrimitiveShape(str, Enum):
    """Primitive shape types for direct mesh construction."""
    CUBE = "cube"
    PLANE = "plane"
    CIRCLE = "circle"
    UV_SPHERE = "uv_sphere"
    ICOSPHERE = "icosphere"
    CYLINDER = "cylinder"
    CONE = "cone"
    TORUS = "torus"


@dataclass
class MeshData:
    """Raw mesh data."""
    vertices: List[Tuple[float, float, float]] = field(default_factory=list)
    edges: List[Tuple[int, int]] = field(default_factory=list)
    faces: List[List[int]] = field(default_factory=list)
    uvs: List[Tuple[float, float]] = field(default_factory=list)
    normals: List[Tuple[float, float, float]] = field(default_factory=list)
    vertex_colors: List[Tuple[float, float, float, float]] = field(default_factory=list)
    vertex_groups: Dict[str, List[Tuple[int, float]]] = field(default_factory=dict)


class GeometryFactory:
    """Factory for creating procedural geometry."""

    @staticmethod
    def create_cube(size: float = 1.0, **kwargs) -> MeshData:
        """Create a cube mesh."""
        half = size / 2.0
        vertices = [
            (-half, -half, -half), (half, -half, -half),
            (half, half, -half), (-half, half, -half),
            (-half, -half, half), (half, -half, half),
            (half, half, half), (-half, half, half),
        ]
        faces = [
            [0, 1, 2, 3], [4, 7, 6, 5],
            [0, 4, 5, 1], [2, 6, 7, 3],
            [0, 3, 7, 4], [1, 5, 6, 2],
        ]
        uvs = [
            (0, 0), (1, 0), (1, 1), (0, 1),
            (0, 0), (1, 0), (1, 1), (0, 1),
        ]
        normals = GeometryFactory._calculate_normals(vertices, faces)
        return MeshData(vertices=vertices, faces=faces, uvs=uvs, normals=normals)

    @staticmethod
    def create_plane(width: float = 1.0, height: float = 1.0, **kwargs) -> MeshData:
        """Create a plane mesh."""
        hw, hh = width / 2.0, height / 2.0
        vertices = [
            (-hw, -hh, 0), (hw, -hh, 0),
            (hw, hh, 0), (-hw, hh, 0),
        ]
        faces = [[0, 1, 2, 3]]
        uvs = [(0, 0), (1, 0), (1, 1), (0, 1)]
        normals = [(0, 0, 1)] * 4
        return MeshData(vertices=vertices, faces=faces, uvs=uvs, normals=normals)

    @staticmethod
    def create_circle(radius: float = 1.0, segments: int = 32, **kwargs) -> MeshData:
        """Create a circle mesh (filled)."""
        vertices = [(0, 0, 0)]
        uvs = [(0.5, 0.5)]
        for i in range(segments):
            angle = 2 * math.pi * i / segments
            vertices.append((radius * math.cos(angle), radius * math.sin(angle), 0))
            uvs.append((0.5 + 0.5 * math.cos(angle), 0.5 + 0.5 * math.sin(angle)))
        faces = []
        for i in range(1, segments):
            faces.append([0, i, i + 1])
        faces.append([0, segments, 1])
        normals = [(0, 0, 1)] * len(vertices)
        return MeshData(vertices=vertices, faces=faces, uvs=uvs, normals=normals)

    @staticmethod
    def create_ring(radius: float = 1.0, inner_radius: float = 0.5, segments: int = 32, **kwargs) -> MeshData:
        """Create a ring mesh."""
        vertices = []
        uvs = []
        for i in range(segments):
            angle = 2 * math.pi * i / segments
            cos_a, sin_a = math.cos(angle), math.sin(angle)
            vertices.append((radius * cos_a, radius * sin_a, 0))
            vertices.append((inner_radius * cos_a, inner_radius * sin_a, 0))
            uvs.append(((cos_a + 1) / 2, (sin_a + 1) / 2))
            uvs.append(((cos_a + 1) / 2 * inner_radius / radius, (sin_a + 1) / 2 * inner_radius / radius))
        faces = []
        for i in range(segments):
            i2 = (i + 1) % segments
            faces.append([i * 2, i2 * 2, i2 * 2 + 1, i * 2 + 1])
        normals = [(0, 0, 1)] * len(vertices)
        return MeshData(vertices=vertices, faces=faces, uvs=uvs, normals=normals)

    @staticmethod
    def create_uv_sphere(radius: float = 1.0, segments: int = 32, rings: int = 16, **kwargs) -> MeshData:
        """Create a UV sphere mesh."""
        vertices = []
        uvs = []
        for ring in range(rings + 1):
            phi = math.pi * ring / rings
            for seg in range(segments):
                theta = 2 * math.pi * seg / segments
                x = radius * math.sin(phi) * math.cos(theta)
                y = radius * math.sin(phi) * math.sin(theta)
                z = radius * math.cos(phi)
                vertices.append((x, y, z))
                uvs.append((seg / segments, ring / rings))
        faces = []
        for ring in range(rings):
            for seg in range(segments):
                next_seg = (seg + 1) % segments
                v1 = ring * segments + seg
                v2 = ring * segments + next_seg
                v3 = (ring + 1) * segments + next_seg
                v4 = (ring + 1) * segments + seg
                faces.append([v1, v2, v3, v4])
        normals = GeometryFactory._calculate_normals(vertices, faces)
        return MeshData(vertices=vertices, faces=faces, uvs=uvs, normals=normals)

    @staticmethod
    def create_icosphere(radius: float = 1.0, subdivisions: int = 2, **kwargs) -> MeshData:
        """Create an icosphere mesh."""
        # Icosahedron vertices
        t = (1.0 + math.sqrt(5.0)) / 2.0
        vertices = [
            (-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0),
            (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
            (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1),
        ]
        faces = [
            [0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11],
            [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8],
            [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9],
            [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1],
        ]

        # Subdivide
        for _ in range(subdivisions):
            new_faces = []
            edge_midpoints = {}
            for face in faces:
                v1, v2, v3 = face
                v12 = GeometryFactory._get_midpoint(edge_midpoints, vertices, v1, v2)
                v23 = GeometryFactory._get_midpoint(edge_midpoints, vertices, v2, v3)
                v31 = GeometryFactory._get_midpoint(edge_midpoints, vertices, v3, v1)
                new_faces.extend([
                    [v1, v12, v31],
                    [v2, v23, v12],
                    [v3, v31, v23],
                    [v12, v23, v31],
                ])
            faces = new_faces

        # Normalize and scale
        for i, v in enumerate(vertices):
            length = math.sqrt(v[0]**2 + v[1]**2 + v[2]**2)
            if length > 0:
                vertices[i] = (v[0] * radius / length, v[1] * radius / length, v[2] * radius / length)

        uvs = GeometryFactory._generate_spherical_uvs(vertices)
        normals = GeometryFactory._calculate_normals(vertices, faces)
        return MeshData(vertices=vertices, faces=faces, uvs=uvs, normals=normals)

    @staticmethod
    def _get_midpoint(cache: Dict, vertices: List, i1: int, i2: int) -> int:
        """Get or create midpoint of edge."""
        key = tuple(sorted([i1, i2]))
        if key in cache:
            return cache[key]
        v1, v2 = vertices[i1], vertices[i2]
        mid = ((v1[0] + v2[0]) / 2, (v1[1] + v2[1]) / 2, (v1[2] + v2[2]) / 2)
        cache[key] = len(vertices)
        vertices.append(mid)
        return cache[key]

    @staticmethod
    def _generate_spherical_uvs(vertices: List[Tuple[float, float, float]]) -> List[Tuple[float, float]]:
        """Generate UV coordinates for spherical mapping."""
        uvs = []
        for v in vertices:
            x, y, z = v
            u = 0.5 + math.atan2(z, x) / (2 * math.pi)
            v_coord = 0.5 - math.asin(y) / math.pi
            uvs.append((u, v_coord))
        return uvs

    @staticmethod
    def create_cylinder(radius: float = 1.0, height: float = 2.0, segments: int = 32, capped: bool = True, **kwargs) -> MeshData:
        """Create a cylinder mesh."""
        vertices = []
        uvs = []
        half_h = height / 2.0

        # Side vertices
        for i in range(segments):
            angle = 2 * math.pi * i / segments
            cos_a, sin_a = math.cos(angle), math.sin(angle)
            # Bottom
            vertices.append((radius * cos_a, radius * sin_a, -half_h))
            uvs.append((i / segments, 0))
            # Top
            vertices.append((radius * cos_a, radius * sin_a, half_h))
            uvs.append((i / segments, 1))

        faces = []
        for i in range(segments):
            i2 = (i + 1) % segments
            b1, t1 = i * 2, i * 2 + 1
            b2, t2 = i2 * 2, i2 * 2 + 1
            faces.append([b1, b2, t2, t1])

        if capped:
            # Bottom cap
            center_b = len(vertices)
            vertices.append((0, 0, -half_h))
            uvs.append((0.5, 0.5))
            for i in range(segments):
                i2 = (i + 1) % segments
                faces.append([center_b, i2 * 2, i * 2])

            # Top cap
            center_t = len(vertices)
            vertices.append((0, 0, half_h))
            uvs.append((0.5, 0.5))
            for i in range(segments):
                i2 = (i + 1) % segments
                faces.append([center_t, i * 2 + 1, i2 * 2 + 1])

        normals = GeometryFactory._calculate_normals(vertices, faces)
        return MeshData(vertices=vertices, faces=faces, uvs=uvs, normals=normals)

    @staticmethod
    def create_cone(radius: float = 1.0, height: float = 2.0, segments: int = 32, capped: bool = True, **kwargs) -> MeshData:
        """Create a cone mesh."""
        vertices = []
        uvs = []
        half_h = height / 2.0

        # Apex
        vertices.append((0, 0, half_h))
        uvs.append((0.5, 0.5))

        # Base ring
        for i in range(segments):
            angle = 2 * math.pi * i / segments
            cos_a, sin_a = math.cos(angle), math.sin(angle)
            vertices.append((radius * cos_a, radius * sin_a, -half_h))
            uvs.append((i / segments, 0))

        faces = []
        for i in range(segments):
            i2 = (i + 1) % segments
            faces.append([0, i + 1, i2 + 1])

        if capped:
            # Base cap
            center_b = len(vertices)
            vertices.append((0, 0, -half_h))
            uvs.append((0.5, 0.5))
            for i in range(segments):
                i2 = (i + 1) % segments
                faces.append([center_b, i2 + 1, i + 1])

        normals = GeometryFactory._calculate_normals(vertices, faces)
        return MeshData(vertices=vertices, faces=faces, uvs=uvs, normals=normals)

    @staticmethod
    def create_torus(major_radius: float = 1.0, minor_radius: float = 0.3,
                     major_segments: int = 32, minor_segments: int = 16, **kwargs) -> MeshData:
        """Create a torus mesh."""
        vertices = []
        uvs = []
        for i in range(major_segments):
            u = i / major_segments
            angle_u = 2 * math.pi * u
            cos_u, sin_u = math.cos(angle_u), math.sin(angle_u)
            for j in range(minor_segments):
                v = j / minor_segments
                angle_v = 2 * math.pi * v
                cos_v, sin_v = math.cos(angle_v), math.sin(angle_v)
                x = (major_radius + minor_radius * cos_v) * cos_u
                y = (major_radius + minor_radius * cos_v) * sin_u
                z = minor_radius * sin_v
                vertices.append((x, y, z))
                uvs.append((u, v))

        faces = []
        for i in range(major_segments):
            i2 = (i + 1) % major_segments
            for j in range(minor_segments):
                j2 = (j + 1) % minor_segments
                v1 = i * minor_segments + j
                v2 = i * minor_segments + j2
                v3 = i2 * minor_segments + j2
                v4 = i2 * minor_segments + j
                faces.append([v1, v2, v3, v4])

        normals = GeometryFactory._calculate_normals(vertices, faces)
        return MeshData(vertices=vertices, faces=faces, uvs=uvs, normals=normals)

    @staticmethod
    def create_line(start: Vector3, end: Vector3, **kwargs) -> MeshData:
        """Create a line mesh."""
        vertices = [start.to_tuple(), end.to_tuple()]
        edges = [(0, 1)]
        uvs = [(0, 0), (1, 0)]
        normals = [(0, 0, 1), (0, 0, 1)]
        return MeshData(vertices=vertices, edges=edges, uvs=uvs, normals=normals)

    @staticmethod
    def create_curve(points: List[Vector3], resolution: int = 12, **kwargs) -> MeshData:
        """Create a curve mesh from control points (cubic Bezier)."""
        if len(points) < 2:
            return MeshData()

        vertices = []
        uvs = []
        edges = []

        for i in range(len(points) - 1):
            p0 = points[i]
            p3 = points[i + 1]
            # Generate control points for smooth curve
            if i == 0:
                p1 = Vector3(
                    p0.x + (p3.x - p0.x) / 3,
                    p0.y + (p3.y - p0.y) / 3,
                    p0.z + (p3.z - p0.z) / 3
                )
            else:
                prev_p2 = Vector3(
                    points[i - 1].x + (points[i].x - points[i - 1].x) * 2 / 3,
                    points[i - 1].y + (points[i].y - points[i - 1].y) * 2 / 3,
                    points[i - 1].z + (points[i].z - points[i - 1].z) * 2 / 3
                )
                p1 = Vector3(
                    2 * p0.x - prev_p2.x,
                    2 * p0.y - prev_p2.y,
                    2 * p0.z - prev_p2.z
                )

            if i == len(points) - 2:
                p2 = Vector3(
                    p3.x - (p3.x - p0.x) / 3,
                    p3.y - (p3.y - p0.y) / 3,
                    p3.z - (p3.z - p0.z) / 3
                )
            else:
                p2 = Vector3(
                    p3.x - (p3.x - p0.x) / 3,
                    p3.y - (p3.y - p0.y) / 3,
                    p3.z - (p3.z - p0.z) / 3
                )

            for j in range(resolution):
                t = j / resolution
                omt = 1 - t
                x = omt**3 * p0.x + 3 * omt**2 * t * p1.x + 3 * omt * t**2 * p2.x + t**3 * p3.x
                y = omt**3 * p0.y + 3 * omt**2 * t * p1.y + 3 * omt * t**2 * p2.y + t**3 * p3.y
                z = omt**3 * p0.z + 3 * omt**2 * t * p1.z + 3 * omt * t**2 * p2.z + t**3 * p3.z
                vertices.append((x, y, z))
                uvs.append((i + t, 0))
                if j > 0:
                    edges.append((len(vertices) - 2, len(vertices) - 1))

        # Add final point
        vertices.append(points[-1].to_tuple())
        uvs.append((len(points) - 1, 0))
        edges.append((len(vertices) - 2, len(vertices) - 1))

        normals = [(0, 0, 1)] * len(vertices)
        return MeshData(vertices=vertices, edges=edges, uvs=uvs, normals=normals)

    @staticmethod
    def create_arrow(length: float = 1.0, head_length: float = 0.2, head_radius: float = 0.1,
                     shaft_radius: float = 0.05, segments: int = 16, **kwargs) -> MeshData:
        """Create an arrow mesh."""
        # Combine cylinder (shaft) and cone (head)
        shaft = GeometryFactory.create_cylinder(
            radius=shaft_radius,
            height=length - head_length,
            segments=segments,
            capped=False
        )
        head = GeometryFactory.create_cone(
            radius=head_radius,
            height=head_length,
            segments=segments,
            capped=True
        )

        # Offset head to end of shaft
        offset = length - head_length / 2 - (length - head_length) / 2
        head_vertices = [(v[0], v[1], v[2] + offset) for v in head.vertices]

        # Combine meshes
        vertices = shaft.vertices + head_vertices
        faces = shaft.faces + [[f[0] + len(shaft.vertices) for f in face] for face in head.faces]
        uvs = shaft.uvs + head.uvs
        normals = GeometryFactory._calculate_normals(vertices, faces)
        return MeshData(vertices=vertices, faces=faces, uvs=uvs, normals=normals)

    @staticmethod
    def create_axis(length: float = 1.0, radius: float = 0.03, **kwargs) -> MeshData:
        """Create coordinate axis (three arrows)."""
        x_arrow = GeometryFactory.create_arrow(length=length, head_length=length*0.1, head_radius=radius*3, shaft_radius=radius)
        y_arrow = GeometryFactory.create_arrow(length=length, head_length=length*0.1, head_radius=radius*3, shaft_radius=radius)
        z_arrow = GeometryFactory.create_arrow(length=length, head_length=length*0.1, head_radius=radius*3, shaft_radius=radius)

        # Rotate Y and Z arrows
        import math
        def rotate_vertices(vertices, axis, angle):
            cos_a, sin_a = math.cos(angle), math.sin(angle)
            rotated = []
            for v in vertices:
                x, y, z = v
                if axis == 'x':
                    rotated.append((x, cos_a * y - sin_a * z, sin_a * y + cos_a * z))
                elif axis == 'y':
                    rotated.append((cos_a * x + sin_a * z, y, -sin_a * x + cos_a * z))
                else:
                    rotated.append((cos_a * x - sin_a * y, sin_a * x + cos_a * y, z))
            return rotated

        y_vertices = rotate_vertices(y_arrow.vertices, 'z', math.pi / 2)
        z_vertices = rotate_vertices(z_arrow.vertices, 'y', -math.pi / 2)

        vertices = x_arrow.vertices + y_vertices + z_vertices
        faces = x_arrow.faces + \
                [[f[0] + len(x_arrow.vertices) for f in face] for face in y_arrow.faces] + \
                [[f[0] + len(x_arrow.vertices) + len(y_arrow.vertices) for f in face] for face in z_arrow.faces]
        uvs = x_arrow.uvs + y_arrow.uvs + z_arrow.uvs
        normals = GeometryFactory._calculate_normals(vertices, faces)
        return MeshData(vertices=vertices, faces=faces, uvs=uvs, normals=normals)

    @staticmethod
    def create_grid(size_x: float = 10.0, size_y: float = 10.0, divisions_x: int = 10, divisions_y: int = 10, **kwargs) -> MeshData:
        """Create a grid mesh."""
        vertices = []
        uvs = []
        edges = []

        for i in range(divisions_x + 1):
            x = -size_x / 2 + i * size_x / divisions_x
            for j in range(divisions_y + 1):
                y = -size_y / 2 + j * size_y / divisions_y
                vertices.append((x, y, 0))
                uvs.append((i / divisions_x, j / divisions_y))

        for i in range(divisions_x + 1):
            for j in range(divisions_y + 1):
                idx = i * (divisions_y + 1) + j
                if i < divisions_x:
                    edges.append((idx, idx + divisions_y + 1))
                if j < divisions_y:
                    edges.append((idx, idx + 1))

        faces = []
        for i in range(divisions_x):
            for j in range(divisions_y):
                v1 = i * (divisions_y + 1) + j
                v2 = v1 + 1
                v3 = (i + 1) * (divisions_y + 1) + j + 1
                v4 = (i + 1) * (divisions_y + 1) + j
                faces.append([v1, v2, v3, v4])

        normals = [(0, 0, 1)] * len(vertices)
        return MeshData(vertices=vertices, faces=faces, edges=edges, uvs=uvs, normals=normals)

    @staticmethod
    def create_text(text: str, font_size: float = 1.0, extrusion: float = 0.1,
                    font_family: str = "Inter", **kwargs) -> MeshData:
        """Create text mesh (placeholder - actual implementation needs font rendering)."""
        # This is a placeholder - real implementation would use freetype or similar
        # For now, return a simple plane with dimensions based on text length
        width = len(text) * font_size * 0.6
        height = font_size
        return GeometryFactory.create_plane(width, height)

    @staticmethod
    def _calculate_normals(vertices: List[Tuple[float, float, float]],
                           faces: List[List[int]]) -> List[Tuple[float, float, float]]:
        """Calculate vertex normals from faces."""
        normals = [(0.0, 0.0, 0.0) for _ in vertices]

        for face in faces:
            if len(face) < 3:
                continue
            v0 = vertices[face[0]]
            v1 = vertices[face[1]]
            v2 = vertices[face[2]]

            # Face normal
            u = (v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2])
            v = (v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2])
            nx = u[1] * v[2] - u[2] * v[1]
            ny = u[2] * v[0] - u[0] * v[2]
            nz = u[0] * v[1] - u[1] * v[0]
            length = math.sqrt(nx * nx + ny * ny + nz * nz)
            if length > 0:
                nx, ny, nz = nx / length, ny / length, nz / length

            for idx in face:
                n = normals[idx]
                normals[idx] = (n[0] + nx, n[1] + ny, n[2] + nz)

        # Normalize
        for i, n in enumerate(normals):
            length = math.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2])
            if length > 0:
                normals[i] = (n[0] / length, n[1] / length, n[2] / length)

        return normals


class ObjectFactory:
    """Factory for creating scene objects with geometry and materials."""

    @staticmethod
    def create_primitive(geometry_type: GeometryType, object_id: str = "",
                         transform: Optional[Transform] = None,
                         material: Optional[MaterialProperties] = None,
                         name: str = "",
                         **geometry_params) -> ObjectProperties:
        """Create a primitive object."""
        if not object_id:
            object_id = generate_id(f"{geometry_type.value}_")

        if not transform:
            transform = Transform()

        geometry = GeometryParameters(**geometry_params)

        return ObjectProperties(
            object_id=object_id,
            object_type=geometry_type,
            name=name or geometry_type.value,
            transform=transform,
            geometry=geometry,
            material=material,
        )

    @staticmethod
    def create_cube(object_id: str = "", size: float = 1.0, **kwargs) -> ObjectProperties:
        return ObjectFactory.create_primitive(GeometryType.CUBE, object_id, width=size, height=size, depth=size, **kwargs)

    @staticmethod
    def create_sphere(object_id: str = "", radius: float = 0.5, **kwargs) -> ObjectProperties:
        return ObjectFactory.create_primitive(GeometryType.UV_SPHERE, object_id, radius=radius, **kwargs)

    @staticmethod
    def create_cylinder(object_id: str = "", radius: float = 0.5, height: float = 1.0, **kwargs) -> ObjectProperties:
        return ObjectFactory.create_primitive(GeometryType.CYLINDER, object_id, radius=radius, height=height, **kwargs)

    @staticmethod
    def create_cone(object_id: str = "", radius: float = 0.5, height: float = 1.0, **kwargs) -> ObjectProperties:
        return ObjectFactory.create_primitive(GeometryType.CONE, object_id, radius=radius, height=height, **kwargs)

    @staticmethod
    def create_torus(object_id: str = "", major_radius: float = 1.0, minor_radius: float = 0.3, **kwargs) -> ObjectProperties:
        return ObjectFactory.create_primitive(GeometryType.TORUS, object_id, radius=major_radius, radius_top=minor_radius, **kwargs)

    @staticmethod
    def create_plane(object_id: str = "", width: float = 1.0, height: float = 1.0, **kwargs) -> ObjectProperties:
        return ObjectFactory.create_primitive(GeometryType.PLANE, object_id, width=width, height=height, **kwargs)

    @staticmethod
    def create_circle(object_id: str = "", radius: float = 0.5, **kwargs) -> ObjectProperties:
        return ObjectFactory.create_primitive(GeometryType.CIRCLE, object_id, radius=radius, **kwargs)

    @staticmethod
    def create_arrow(object_id: str = "", length: float = 1.0, **kwargs) -> ObjectProperties:
        return ObjectFactory.create_primitive(GeometryType.ARROW, object_id, width=length, **kwargs)

    @staticmethod
    def create_axis(object_id: str = "", length: float = 1.0, **kwargs) -> ObjectProperties:
        return ObjectFactory.create_primitive(GeometryType.AXIS, object_id, width=length, **kwargs)

    @staticmethod
    def create_grid(object_id: str = "", size_x: float = 10.0, size_y: float = 10.0, divisions: int = 10, **kwargs) -> ObjectProperties:
        return ObjectFactory.create_primitive(GeometryType.GRID, object_id, width=size_x, height=size_y, count_x=divisions, count_y=divisions, **kwargs)

    @staticmethod
    def create_line(object_id: str = "", start: Vector3 = None, end: Vector3 = None, **kwargs) -> ObjectProperties:
        return ObjectFactory.create_primitive(GeometryType.LINE, object_id, **kwargs)

    @staticmethod
    def create_curve(object_id: str = "", points: List[Vector3] = None, **kwargs) -> ObjectProperties:
        return ObjectFactory.create_primitive(GeometryType.CURVE, object_id, **kwargs)

    @staticmethod
    def create_text(object_id: str = "", text: str = "", font_size: float = 1.0, **kwargs) -> ObjectProperties:
        return ObjectFactory.create_primitive(GeometryType.TEXT, object_id, text=text, font_size=font_size, **kwargs)


# Geometry Nodes group definitions
GEOMETRY_NODES_GROUPS = {
    "GN_Circle": {
        "description": "Procedural circle with configurable radius and segments",
        "inputs": [
            {"name": "Radius", "type": "FLOAT", "default": 1.0, "min": 0.01},
            {"name": "Segments", "type": "INT", "default": 32, "min": 3, "max": 256},
            {"name": "Fill", "type": "BOOLEAN", "default": True},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_Square": {
        "description": "Procedural square/rectangle",
        "inputs": [
            {"name": "Width", "type": "FLOAT", "default": 1.0, "min": 0.01},
            {"name": "Height", "type": "FLOAT", "default": 1.0, "min": 0.01},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_Cube": {
        "description": "Procedural cube/cuboid",
        "inputs": [
            {"name": "Size X", "type": "FLOAT", "default": 1.0, "min": 0.01},
            {"name": "Size Y", "type": "FLOAT", "default": 1.0, "min": 0.01},
            {"name": "Size Z", "type": "FLOAT", "default": 1.0, "min": 0.01},
            {"name": "Bevel", "type": "FLOAT", "default": 0.0, "min": 0.0},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_Sphere": {
        "description": "Procedural UV sphere or icosphere",
        "inputs": [
            {"name": "Radius", "type": "FLOAT", "default": 1.0, "min": 0.01},
            {"name": "Segments", "type": "INT", "default": 32, "min": 3, "max": 128},
            {"name": "Rings", "type": "INT", "default": 16, "min": 2, "max": 64},
            {"name": "Type", "type": "MENU", "items": ["UV", "Ico"], "default": "UV"},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_Cylinder": {
        "description": "Procedural cylinder",
        "inputs": [
            {"name": "Radius", "type": "FLOAT", "default": 0.5, "min": 0.01},
            {"name": "Height", "type": "FLOAT", "default": 1.0, "min": 0.01},
            {"name": "Segments", "type": "INT", "default": 32, "min": 3, "max": 128},
            {"name": "Capped", "type": "BOOLEAN", "default": True},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_Cone": {
        "description": "Procedural cone",
        "inputs": [
            {"name": "Radius", "type": "FLOAT", "default": 0.5, "min": 0.01},
            {"name": "Height", "type": "FLOAT", "default": 1.0, "min": 0.01},
            {"name": "Segments", "type": "INT", "default": 32, "min": 3, "max": 128},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_Torus": {
        "description": "Procedural torus",
        "inputs": [
            {"name": "Major Radius", "type": "FLOAT", "default": 1.0, "min": 0.01},
            {"name": "Minor Radius", "type": "FLOAT", "default": 0.3, "min": 0.01},
            {"name": "Major Segments", "type": "INT", "default": 32, "min": 3, "max": 128},
            {"name": "Minor Segments", "type": "INT", "default": 16, "min": 3, "max": 64},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_Line": {
        "description": "Procedural line between two points",
        "inputs": [
            {"name": "Start", "type": "VECTOR", "default": [0, 0, 0]},
            {"name": "End", "type": "VECTOR", "default": [1, 0, 0]},
            {"name": "Thickness", "type": "FLOAT", "default": 0.02, "min": 0.001},
            {"name": "Segments", "type": "INT", "default": 4, "min": 3, "max": 32},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_Curve": {
        "description": "Procedural Bezier curve from control points",
        "inputs": [
            {"name": "Control Points", "type": "VECTOR_ARRAY"},
            {"name": "Resolution", "type": "INT", "default": 12, "min": 2, "max": 128},
            {"name": "Thickness", "type": "FLOAT", "default": 0.02, "min": 0.001},
            {"name": "Cyclic", "type": "BOOLEAN", "default": False},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_Grid": {
        "description": "Procedural grid",
        "inputs": [
            {"name": "Size X", "type": "FLOAT", "default": 10.0, "min": 0.01},
            {"name": "Size Y", "type": "FLOAT", "default": 10.0, "min": 0.01},
            {"name": "Divisions X", "type": "INT", "default": 10, "min": 1, "max": 100},
            {"name": "Divisions Y", "type": "INT", "default": 10, "min": 1, "max": 100},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_Array": {
        "description": "Array modifier for repeating objects",
        "inputs": [
            {"name": "Geometry", "type": "GEOMETRY"},
            {"name": "Count X", "type": "INT", "default": 1, "min": 1, "max": 100},
            {"name": "Count Y", "type": "INT", "default": 1, "min": 1, "max": 100},
            {"name": "Count Z", "type": "INT", "default": 1, "min": 1, "max": 100},
            {"name": "Offset X", "type": "FLOAT", "default": 1.0},
            {"name": "Offset Y", "type": "FLOAT", "default": 1.0},
            {"name": "Offset Z", "type": "FLOAT", "default": 1.0},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_RadialArray": {
        "description": "Radial array modifier",
        "inputs": [
            {"name": "Geometry", "type": "GEOMETRY"},
            {"name": "Count", "type": "INT", "default": 8, "min": 1, "max": 100},
            {"name": "Radius", "type": "FLOAT", "default": 1.0, "min": 0.01},
            {"name": "Start Angle", "type": "FLOAT", "default": 0.0},
            {"name": "End Angle", "type": "FLOAT", "default": 360.0},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_RepeatedObjects": {
        "description": "Instance objects at points",
        "inputs": [
            {"name": "Object", "type": "OBJECT"},
            {"name": "Points", "type": "POINTS"},
            {"name": "Scale", "type": "FLOAT", "default": 1.0},
            {"name": "Random Scale", "type": "FLOAT", "default": 0.0},
            {"name": "Rotation", "type": "VECTOR", "default": [0, 0, 0]},
            {"name": "Random Rotation", "type": "FLOAT", "default": 0.0},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_Vector": {
        "description": "Vector visualization with arrow",
        "inputs": [
            {"name": "Origin", "type": "VECTOR", "default": [0, 0, 0]},
            {"name": "Direction", "type": "VECTOR", "default": [1, 0, 0]},
            {"name": "Length", "type": "FLOAT", "default": 1.0},
            {"name": "Shaft Radius", "type": "FLOAT", "default": 0.03},
            {"name": "Head Radius", "type": "FLOAT", "default": 0.1},
            {"name": "Head Length", "type": "FLOAT", "default": 0.2},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_VectorField": {
        "description": "Vector field visualization",
        "inputs": [
            {"name": "Grid Size", "type": "INT", "default": 5, "min": 1, "max": 50},
            {"name": "Spacing", "type": "FLOAT", "default": 1.0},
            {"name": "Vector Function", "type": "STRING", "default": "x, y, 0"},
            {"name": "Scale", "type": "FLOAT", "default": 0.5},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_FunctionSurface": {
        "description": "Mathematical surface from function z = f(x, y)",
        "inputs": [
            {"name": "Function", "type": "STRING", "default": "sin(x) * cos(y)"},
            {"name": "X Range", "type": "VECTOR", "default": [-3, 3]},
            {"name": "Y Range", "type": "VECTOR", "default": [-3, 3]},
            {"name": "Resolution", "type": "INT", "default": 50, "min": 5, "max": 200},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_ParametricCurve": {
        "description": "Parametric curve x(t), y(t), z(t)",
        "inputs": [
            {"name": "X Function", "type": "STRING", "default": "cos(t)"},
            {"name": "Y Function", "type": "STRING", "default": "sin(t)"},
            {"name": "Z Function", "type": "STRING", "default": "0"},
            {"name": "T Min", "type": "FLOAT", "default": 0.0},
            {"name": "T Max", "type": "FLOAT", "default": 6.28},
            {"name": "Resolution", "type": "INT", "default": 100, "min": 10, "max": 1000},
            {"name": "Thickness", "type": "FLOAT", "default": 0.05},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_ParametricSurface": {
        "description": "Parametric surface x(u,v), y(u,v), z(u,v)",
        "inputs": [
            {"name": "X Function", "type": "STRING", "default": "cos(u) * sin(v)"},
            {"name": "Y Function", "type": "STRING", "default": "sin(u) * sin(v)"},
            {"name": "Z Function", "type": "STRING", "default": "cos(v)"},
            {"name": "U Min", "type": "FLOAT", "default": 0.0},
            {"name": "U Max", "type": "FLOAT", "default": 6.28},
            {"name": "V Min", "type": "FLOAT", "default": 0.0},
            {"name": "V Max", "type": "FLOAT", "default": 3.14},
            {"name": "U Resolution", "type": "INT", "default": 32, "min": 4, "max": 128},
            {"name": "V Resolution", "type": "INT", "default": 16, "min": 4, "max": 64},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_GraphNodes": {
        "description": "Graph node instances",
        "inputs": [
            {"name": "Node Positions", "type": "VECTOR_ARRAY"},
            {"name": "Node Radius", "type": "FLOAT", "default": 0.3},
            {"name": "Node Style", "type": "MENU", "items": ["Sphere", "Cube", "Cylinder"], "default": "Sphere"},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_GraphEdges": {
        "description": "Graph edge connections",
        "inputs": [
            {"name": "Node Positions", "type": "VECTOR_ARRAY"},
            {"name": "Edges", "type": "INT_ARRAY_2D"},
            {"name": "Thickness", "type": "FLOAT", "default": 0.05},
            {"name": "Curved", "type": "BOOLEAN", "default": False},
            {"name": "Curve Factor", "type": "FLOAT", "default": 0.3},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_TreeNodes": {
        "description": "Tree structure nodes",
        "inputs": [
            {"name": "Node Data", "type": "JSON"},
            {"name": "Layout", "type": "MENU", "items": ["Layered", "Radial", "Force"], "default": "Layered"},
            {"name": "Node Spacing", "type": "FLOAT", "default": 1.5},
            {"name": "Level Spacing", "type": "FLOAT", "default": 2.0},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}, {"name": "Positions", "type": "VECTOR_ARRAY"}],
    },
    "GN_TreeConnections": {
        "description": "Tree structure connections",
        "inputs": [
            {"name": "Node Positions", "type": "VECTOR_ARRAY"},
            {"name": "Parent Indices", "type": "INT_ARRAY"},
            {"name": "Thickness", "type": "FLOAT", "default": 0.04},
            {"name": "Style", "type": "MENU", "items": ["Straight", "Curved", "Orthogonal"], "default": "Curved"},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_ArrayElements": {
        "description": "Array data structure visualization",
        "inputs": [
            {"name": "Values", "type": "STRING_ARRAY"},
            {"name": "Cell Size", "type": "FLOAT", "default": 1.0},
            {"name": "Spacing", "type": "FLOAT", "default": 0.1},
            {"name": "Show Indices", "type": "BOOLEAN", "default": True},
            {"name": "Highlight Index", "type": "INT", "default": -1},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_StackElements": {
        "description": "Stack data structure visualization",
        "inputs": [
            {"name": "Values", "type": "STRING_ARRAY"},
            {"name": "Cell Size", "type": "FLOAT", "default": 1.0},
            {"name": "Direction", "type": "MENU", "items": ["Up", "Down", "Left", "Right"], "default": "Up"},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_QueueElements": {
        "description": "Queue data structure visualization",
        "inputs": [
            {"name": "Values", "type": "STRING_ARRAY"},
            {"name": "Cell Size", "type": "FLOAT", "default": 1.0},
            {"name": "Front Index", "type": "INT", "default": 0},
            {"name": "Direction", "type": "MENU", "items": ["Horizontal", "Vertical"], "default": "Horizontal"},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_Trajectory": {
        "description": "Physics trajectory path",
        "inputs": [
            {"name": "Initial Position", "type": "VECTOR", "default": [0, 0, 0]},
            {"name": "Initial Velocity", "type": "VECTOR", "default": [1, 1, 0]},
            {"name": "Acceleration", "type": "VECTOR", "default": [0, -9.81, 0]},
            {"name": "Time Steps", "type": "INT", "default": 100},
            {"name": "Time Step", "type": "FLOAT", "default": 0.1},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}, {"name": "Positions", "type": "VECTOR_ARRAY"}],
    },
    "GN_MotionTrail": {
        "description": "Motion trail for moving object",
        "inputs": [
            {"name": "Positions", "type": "VECTOR_ARRAY"},
            {"name": "Trail Length", "type": "INT", "default": 20},
            {"name": "Fade", "type": "BOOLEAN", "default": True},
            {"name": "Width", "type": "FLOAT", "default": 0.1},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_ParticleDistribution": {
        "description": "Particle distribution on surface",
        "inputs": [
            {"name": "Geometry", "type": "GEOMETRY"},
            {"name": "Count", "type": "INT", "default": 100, "min": 1, "max": 10000},
            {"name": "Distribution", "type": "MENU", "items": ["Random", "Poisson", "Grid"], "default": "Poisson"},
            {"name": "Scale", "type": "FLOAT", "default": 1.0},
            {"name": "Random Scale", "type": "FLOAT", "default": 0.0},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
    "GN_Orbit": {
        "description": "Orbital path",
        "inputs": [
            {"name": "Center", "type": "VECTOR", "default": [0, 0, 0]},
            {"name": "Radius", "type": "FLOAT", "default": 1.0},
            {"name": "Inclination", "type": "FLOAT", "default": 0.0},
            {"name": "Eccentricity", "type": "FLOAT", "default": 0.0},
            {"name": "Resolution", "type": "INT", "default": 64},
        ],
        "outputs": [{"name": "Geometry", "type": "GEOMETRY"}],
    },
}


def get_geometry_nodes_group(name: str) -> Optional[Dict[str, Any]]:
    """Get geometry nodes group definition by name."""
    return GEOMETRY_NODES_GROUPS.get(name)


def list_geometry_nodes_groups() -> List[str]:
    """List all available geometry nodes groups."""
    return list(GEOMETRY_NODES_GROUPS.keys())


__all__ = [
    "PrimitiveShape",
    "MeshData",
    "GeometryFactory",
    "ObjectFactory",
    "GEOMETRY_NODES_GROUPS",
    "get_geometry_nodes_group",
    "list_geometry_nodes_groups",
]