"""Step 1 of the template build: data schemas (user structs) and the shared data tables."""
from tb import TB

D = "/Game/SI/Data"


def color(r, g, b, a=1.0):
    return {"R": r, "G": g, "B": b, "A": a}


def build(t):
    # One row of the script (台本). `Params` keeps the schema open: new beat types never change the struct.
    t.ensure_struct(D, "S_SI_Beat", [
        ("Type", "name"), ("Actor", "name"), ("Target", "name"), ("Text", "string"),
        ("Sound", "obj:/Script/Engine.SoundBase"),
        ("bWait", "bool", {"defaultValue": "true"}), ("Duration", "float"),
        ("Params", "string", {"containerType": "Map"}),  # Map<String,String>: the tool keys maps by String
    ])
    t.ensure_struct(D, "S_SI_Shot", [
        ("Mode", "name"), ("Azimuth", "float"), ("Elevation", "float"), ("Distance", "float"),
        ("AimBone", "name"), ("AimZ", "float"), ("FOV", "float", {"defaultValue": "40.0"}),
    ])
    t.ensure_struct(D, "S_SI_Gesture", [
        ("Anim", "obj:/Script/Engine.AnimSequence"), ("bUpperBody", "bool"), ("bLoop", "bool"),
        ("BlendIn", "float", {"defaultValue": "0.25"}), ("BlendOut", "float", {"defaultValue": "0.3"}),
        ("PlayRate", "float", {"defaultValue": "1.0"}),
    ])
    t.ensure_struct(D, "S_SI_Mood", [
        ("SunPitch", "float"), ("SunYaw", "float"), ("SunIntensity", "float"), ("SunColor", "LinearColor"),
        ("MoonPitch", "float"), ("MoonYaw", "float"), ("MoonIntensity", "float"), ("MoonColor", "LinearColor"),
        ("SkyIntensity", "float"), ("SkyColor", "LinearColor"),
        ("FogDensity", "float"), ("FogFalloff", "float"), ("FogColor", "LinearColor"),
        ("Stars", "float"), ("Exposure", "float"), ("Saturation", "float"), ("Contrast", "float"),
        ("Tint", "LinearColor"), ("Temperature", "float"), ("Bloom", "float"), ("Vignette", "float"),
        # soft light from the camera's side that only reaches characters: faces stay readable at night and against the light
        ("Fill", "float"), ("FillColor", "LinearColor"),
    ])

    shots = [
        # Mode       Az   El   Dist  AimBone      AimZ  FOV      (distances are for a 180 cm character; the rig scales them)
        ("CU",   "Orbit", 14,  0,  190,  "head",      6,   30),
        ("MCU",  "Orbit", 20,  2,  285,  "head",     -9,   34),
        ("MS",   "Orbit", 24,  4,  355,  "spine_05",  0,   38),
        ("FS",   "Orbit", 22,  6,  625,  "pelvis",    1,   42),
        ("WS",   "Orbit", 30, 12, 1000,  "pelvis",   20,   48),
        ("EST",  "Orbit", 35, 22, 1900,  "pelvis",   40,   55),
        ("LOW",  "Orbit", 15, -14, 330,  "spine_05",  0,   40),
        ("HIGH", "Orbit", 20, 38,  560,  "pelvis",    0,   42),
        ("TOP",  "Orbit",  0, 84,  800,  "pelvis",    0,   45),
        ("BACK", "Orbit", 168, 12, 380,  "head",      0,   45),
        ("SIDE", "Orbit", 88,  3,  340,  "spine_04",  0,   38),
        ("OTS",  "OTS",   31, 10,  120,  "head",     -6,   34),   # Az = sideways offset (cm at a 34 degree lens), El = raise (cm), Dist = behind the partner's head (cm)
        ("TWO",  "Two",    0,  5,  360,  "spine_04",  6,   40),
        ("POV",  "POV",    0,  0,    0,  "head",      0,   55),
        ("CAM",  "Marker", 0,  0,    0,  "head",      0,   45),   # camera at a marker (beat param cam=<marker id>)
    ]
    t.fill_table(D, "DT_SI_Shots", D + "/S_SI_Shot", [
        {"Name": n, "Mode": m, "Azimuth": az, "Elevation": el, "Distance": d, "AimBone": b, "AimZ": z, "FOV": f}
        for (n, m, az, el, d, b, z, f) in shots])

    W = color(1, 1, 1)
    moods = [
        dict(Name="day_clear", SunPitch=-48, SunYaw=35, SunIntensity=6.0, SunColor=color(1.0, 0.96, 0.9), MoonPitch=60, MoonYaw=200, MoonIntensity=0.0,
             MoonColor=color(0.6, 0.72, 1.0), SkyIntensity=1.0, SkyColor=W, FogDensity=0.012, FogFalloff=0.2, FogColor=color(0.45, 0.6, 0.85),
             Stars=0.0, Exposure=0.0, Saturation=1.0, Contrast=1.0, Tint=W, Temperature=6500, Bloom=0.5, Vignette=0.3, Fill=0.0, FillColor=W),
        dict(Name="golden_hour", SunPitch=-12, SunYaw=60, SunIntensity=4.0, SunColor=color(1.0, 0.72, 0.45), MoonPitch=60, MoonYaw=200, MoonIntensity=0.0,
             MoonColor=color(0.6, 0.72, 1.0), SkyIntensity=1.0, SkyColor=color(1.0, 0.9, 0.82), FogDensity=0.02, FogFalloff=0.2, FogColor=color(0.85, 0.62, 0.45),
             Stars=0.0, Exposure=0.2, Saturation=1.08, Contrast=1.03, Tint=color(1.0, 0.96, 0.9), Temperature=6000, Bloom=0.8, Vignette=0.4, Fill=0.35, FillColor=color(1.0, 0.9, 0.8)),
        dict(Name="dusk", SunPitch=-2, SunYaw=75, SunIntensity=1.2, SunColor=color(1.0, 0.5, 0.35), MoonPitch=-35, MoonYaw=230, MoonIntensity=0.15,
             MoonColor=color(0.6, 0.72, 1.0), SkyIntensity=1.2, SkyColor=color(0.8, 0.75, 1.0), FogDensity=0.04, FogFalloff=0.2, FogColor=color(0.45, 0.35, 0.55),
             Stars=0.35, Exposure=0.6, Saturation=1.0, Contrast=1.02, Tint=color(0.95, 0.93, 1.0), Temperature=6200, Bloom=0.8, Vignette=0.45, Fill=0.45, FillColor=color(0.9, 0.88, 1.0)),
        # the quarter of an hour when the clouds burn (晚霞 / 火烧云): the sun 4 degrees above the horizon, everything orange
        dict(Name="sunset", SunPitch=-4, SunYaw=75, SunIntensity=2.6, SunColor=color(1.0, 0.46, 0.22), MoonPitch=-35, MoonYaw=230, MoonIntensity=0.0,
             MoonColor=color(0.6, 0.72, 1.0), SkyIntensity=1.25, SkyColor=color(1.0, 0.80, 0.74), FogDensity=0.03, FogFalloff=0.2, FogColor=color(0.95, 0.46, 0.28),
             Stars=0.0, Exposure=0.45, Saturation=1.12, Contrast=1.03, Tint=color(1.0, 0.94, 0.9), Temperature=6500, Bloom=1.0, Vignette=0.45, Fill=0.5, FillColor=color(1.0, 0.86, 0.78)),
        dict(Name="night_moon", SunPitch=40, SunYaw=75, SunIntensity=0.0, SunColor=W, MoonPitch=-42, MoonYaw=215, MoonIntensity=1.3,
             MoonColor=color(0.62, 0.76, 1.0), SkyIntensity=1.0, SkyColor=color(0.55, 0.68, 1.0), FogDensity=0.02, FogFalloff=0.25, FogColor=color(0.12, 0.18, 0.32),
             Stars=1.0, Exposure=0.4, Saturation=0.92, Contrast=1.05, Tint=color(0.9, 0.95, 1.0), Temperature=7200, Bloom=1.0, Vignette=0.5, Fill=0.7, FillColor=color(0.82, 0.9, 1.0)),
        dict(Name="night_dark", SunPitch=40, SunYaw=75, SunIntensity=0.0, SunColor=W, MoonPitch=-25, MoonYaw=250, MoonIntensity=0.25,
             MoonColor=color(0.55, 0.68, 1.0), SkyIntensity=1.2, SkyColor=color(0.5, 0.6, 1.0), FogDensity=0.035, FogFalloff=0.25, FogColor=color(0.06, 0.09, 0.18),
             Stars=0.8, Exposure=1.2, Saturation=0.85, Contrast=1.08, Tint=color(0.88, 0.93, 1.0), Temperature=7500, Bloom=1.2, Vignette=0.6, Fill=0.28, FillColor=color(0.8, 0.88, 1.0)),
        dict(Name="overcast", SunPitch=-55, SunYaw=20, SunIntensity=1.5, SunColor=color(0.9, 0.93, 1.0), MoonPitch=60, MoonYaw=200, MoonIntensity=0.0,
             MoonColor=W, SkyIntensity=1.6, SkyColor=color(0.85, 0.9, 1.0), FogDensity=0.06, FogFalloff=0.15, FogColor=color(0.6, 0.65, 0.72),
             Stars=0.0, Exposure=0.2, Saturation=0.85, Contrast=0.98, Tint=W, Temperature=6800, Bloom=0.4, Vignette=0.35, Fill=0.25, FillColor=W),
        dict(Name="indoor_warm", SunPitch=40, SunYaw=75, SunIntensity=0.0, SunColor=W, MoonPitch=-40, MoonYaw=215, MoonIntensity=0.5,
             MoonColor=color(0.62, 0.76, 1.0), SkyIntensity=1.2, SkyColor=color(0.6, 0.7, 1.0), FogDensity=0.01, FogFalloff=0.25, FogColor=color(0.1, 0.12, 0.2),
             Stars=1.0, Exposure=1.4, Saturation=1.0, Contrast=1.03, Tint=color(1.0, 0.96, 0.9), Temperature=6000, Bloom=1.0, Vignette=0.55, Fill=0.45, FillColor=color(1.0, 0.86, 0.7)),
        dict(Name="dream", SunPitch=-30, SunYaw=120, SunIntensity=3.0, SunColor=color(1.0, 0.8, 0.95), MoonPitch=60, MoonYaw=200, MoonIntensity=0.0,
             MoonColor=W, SkyIntensity=1.5, SkyColor=color(1.0, 0.85, 1.0), FogDensity=0.08, FogFalloff=0.12, FogColor=color(0.9, 0.7, 0.95),
             Stars=0.2, Exposure=0.4, Saturation=1.15, Contrast=0.95, Tint=color(1.0, 0.95, 1.0), Temperature=6500, Bloom=2.0, Vignette=0.5, Fill=0.3, FillColor=color(1.0, 0.92, 1.0)),
    ]
    t.fill_table(D, "DT_SI_Moods", D + "/S_SI_Mood", moods)


if __name__ == "__main__":
    build(TB())
