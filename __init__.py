bl_info = {
    "name": "Distribute",
    "author": "Blender Bob",
    "version": (1, 2, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar > Edit Tab > Distribute",
    "description": "Distribute objects evenly on the X, Y, Z axes or along a diagonal, by origin or by bounding box",
    "category": "Object",
}

import bpy
from mathutils import Vector

AXIS_VECTORS = {
    "0": Vector((1.0, 0.0, 0.0)),
    "1": Vector((0.0, 1.0, 0.0)),
    "2": Vector((0.0, 0.0, 1.0)),
}


def world_origin(obj):
    return obj.matrix_world.translation.copy()


def bbox_range(obj, direction):
    """Lowest and highest point of the object's bounding box along a world-space direction."""
    values = [(obj.matrix_world @ Vector(corner)).dot(direction) for corner in obj.bound_box]
    return min(values), max(values)


def farthest_pair(objects):
    """The two objects whose origins are the furthest apart."""
    best = (-1.0, None, None)
    for i, a in enumerate(objects):
        for b in objects[i + 1:]:
            dist = (world_origin(a) - world_origin(b)).length
            if dist > best[0]:
                best = (dist, a, b)
    return best[1], best[2]


class DistributeSelectedOperator(bpy.types.Operator):
    """Distribute the selected objects evenly between the first and the last one"""
    bl_idname = "object.distribute_selected"
    bl_label = "Distribute Selected"
    bl_options = {'REGISTER', 'UNDO'}

    # "0", "1", "2" for X, Y, Z. Anything else means diagonal.
    axis: bpy.props.StringProperty(default="0", options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and len(context.selected_objects) >= 3

    def execute(self, context):
        objects = list(context.selected_objects)
        use_bbox = context.scene.distribute_use_bbox
        diagonal = self.axis not in AXIS_VECTORS

        if diagonal:
            start, end = farthest_pair(objects)
            direction = world_origin(end) - world_origin(start)
            if direction.length < 1e-9:
                self.report({'WARNING'}, "Objects are all at the same place, nothing to distribute")
                return {'CANCELLED'}
            direction.normalize()
        else:
            direction = AXIS_VECTORS[self.axis]

        if use_bbox:
            moves = self.bbox_moves(objects, direction)
        else:
            moves = self.origin_moves(objects, direction, snap_to_line=diagonal)

        # Compute everything first, then move, so one object moving never affects another's result
        for obj, delta in moves:
            obj.matrix_world.translation = world_origin(obj) + delta

        return {'FINISHED'}

    @staticmethod
    def origin_moves(objects, direction, snap_to_line):
        """Equal distance between origins. First and last object stay where they are."""
        objects.sort(key=lambda o: world_origin(o).dot(direction))
        first = world_origin(objects[0])
        last = world_origin(objects[-1])
        count = len(objects) - 1

        moves = []
        for i, obj in enumerate(objects):
            origin = world_origin(obj)
            if snap_to_line:
                # Diagonal: place the objects on the line between both ends
                target = first.lerp(last, i / count)
                moves.append((obj, target - origin))
            else:
                # Axis: only move along that axis
                start = first.dot(direction)
                step = (last.dot(direction) - start) / count
                moves.append((obj, direction * (start + i * step - origin.dot(direction))))
        return moves

    @staticmethod
    def bbox_moves(objects, direction):
        """Equal gap between bounding boxes. The outer edges of the first and last object stay."""
        ranges = {obj: bbox_range(obj, direction) for obj in objects}
        objects.sort(key=lambda o: sum(ranges[o]) * 0.5)

        span = ranges[objects[-1]][1] - ranges[objects[0]][0]
        occupied = sum(high - low for low, high in ranges.values())
        gap = (span - occupied) / (len(objects) - 1)

        moves = []
        cursor = ranges[objects[0]][0]
        for obj in objects:
            low, high = ranges[obj]
            moves.append((obj, direction * (cursor - low)))
            cursor += (high - low) + gap
        return moves


class VIEW3D_PT_distribute_panel(bpy.types.Panel):
    bl_idname = "VIEW3D_PT_distribute_panel"
    bl_label = "Distribute"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Edit"

    def draw(self, context):
        layout = self.layout
        col = layout.column(align=True)
        col.operator("object.distribute_selected", text="Dist X").axis = "0"
        col.operator("object.distribute_selected", text="Dist Y").axis = "1"
        col.operator("object.distribute_selected", text="Dist Z").axis = "2"
        col.operator("object.distribute_selected", text="Diagonal").axis = "DIAGONAL"
        layout.prop(context.scene, "distribute_use_bbox")


def register():
    bpy.types.Scene.distribute_use_bbox = bpy.props.BoolProperty(
        name="Use Bounding Box",
        description="Keep equal gaps between the objects' bounding boxes instead of equal distances between their origins",
        default=False,
    )
    bpy.utils.register_class(DistributeSelectedOperator)
    bpy.utils.register_class(VIEW3D_PT_distribute_panel)


def unregister():
    bpy.utils.unregister_class(VIEW3D_PT_distribute_panel)
    bpy.utils.unregister_class(DistributeSelectedOperator)
    del bpy.types.Scene.distribute_use_bbox


if __name__ == "__main__":
    register()
