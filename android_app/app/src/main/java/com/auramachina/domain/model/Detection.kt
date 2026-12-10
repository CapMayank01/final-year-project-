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
    Engine("Engine"),
    Cylinder("Cylinder"),
    CrankcaseCover("Crankcase Cover"),
    ClutchCover("Clutch Cover"),
    Gears("Gears"),
    SparkPlug("Spark Plug"),
    Carburetor("Carburetor"),
    AirFilter("Air Filter"),
    Battery("Battery"),
    FuelPump("Fuel Pump"),
    FuelTank("Fuel Tank"),
    Exhaust("Exhaust"),
    BrakeLever("Brake Lever"),
    ClutchLever("Clutch Lever"),
    GearShiftLever("Gear Shift Lever"),
    KickStartLever("Kick Start Lever"),
    BrakePedal("Brake Pedal"),
    Handlebar("Handlebar"),
    Grip("Grip"),
    Switch("Switch"),
    MasterCylinder("Master Cylinder"),
    Meter("Meter"),
    BrakeDisc("Brake Disc"),
    Tyre("Tyre"),
    WheelRim("Wheel Rim"),
    ForkAssembly("Fork Assembly"),
    RearShock("Rear Shock"),
    SwingArm("Swing Arm"),
    ChassisFrame("Chassis Frame"),
    ChainSprocket("Chain Sprocket"),
    ChainCover("Chain Cover"),
    Stand("Stand"),
    Headlight("Headlight"),
    Taillight("Taillight"),
    Indicator("Indicator"),
    Seat("Seat"),
    Mirror("Mirror"),
    Footrest("Footrest"),
    SideCover("Side Cover"),
    TankCover("Tank Cover"),
    Cowl("Cowl"),
    Mudguard("Mudguard")
}
