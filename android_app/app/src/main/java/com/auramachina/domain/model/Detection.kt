package com.auramachina.domain.model

data class Detection(
    val label: MachineComponent,
    val confidence: Float,
    val boundingBox: BoundingBox
)

data class BoundingBox(
    val left: Float,
    val top: Float,
    val right: Float,
    val bottom: Float
)

enum class MachineComponent(val displayName: String) {
    Bearing("Bearing"),
    Gear("Gear"),
    Shaft("Shaft"),
    Bolt("Bolt"),
    Coupling("Coupling"),
    Seal("Seal"),
    Pulley("Pulley"),
    Bracket("Bracket")
}
