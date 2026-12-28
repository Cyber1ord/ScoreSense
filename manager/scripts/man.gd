class_name Man
extends RefCounted
## One footballer: where he is and what his face does. He is drawn by his Crew.

var i := 0 ## his row in the crew's picture
var position := Vector3.ZERO
var yaw := 0.0
var visible := true
var speed := Vector2.ZERO
var size := Vector2.ONE ## how broad and how tall
var px := 1000.0 ## how tall he stands in the picture
var close := true ## near enough for a living face
var clock := 0.0 ## for the cloth in the wind
var suit := 0
var who := {}
var face := PackedFloat32Array() ## ten expressions, then closed and open hands
var head: MeshInstance3D
var small: MeshInstance3D ## the simpler head
var tiny: MeshInstance3D ## the one for the TV picture
var tufts: MeshInstance3D
var hair: MeshInstance3D


func _init() -> void:
	face.resize(12)


func feel(what: String, much: float) -> void:
	face[People.LOOKS.find(what)] = much


## the hands: -1 wide open, 0 hanging loose, 1 closed
func hold(much: float) -> void:
	face[10] = maxf(much, 0.0)
	face[11] = maxf(-much, 0.0)
