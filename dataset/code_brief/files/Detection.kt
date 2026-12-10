package com.auramachina.domain.model

data class Detection(
    val component: MachineComponent?,
    val label: String,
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
    Alternator("Alternator"),
    Radiator("Radiator"),
    TimingChainCover("Timing Chain Cover"),
    AirFilterBox("Air Filter Box"),
    SparkPlug("Spark Plug"),
    DriveBelt("Drive Belt"),
    OilFilter("Oil Filter"),
    Battery("Battery")
}
