"""Step 2b: Enhanced Input actions + mapping context for the storytelling controls."""
from tb import TB

CODE = r'''
folder = "/Game/SI/Input"
E.ensure_dir(folder)
tools = unreal.AssetToolsHelpers.get_asset_tools()
def action(name, vtype=unreal.InputActionValueType.BOOLEAN):
    p = folder + "/" + name
    a = E.load(p) if E.exists(p) else tools.create_asset(name, folder, unreal.InputAction, unreal.InputAction_Factory())
    a.set_editor_property("value_type", vtype)
    E.save(a)
    return a
acts = {n: action(n) for n in ("IA_SI_Interact", "IA_SI_Advance", "IA_SI_Run", "IA_SI_Pause")}
acts["IA_SI_Pause"].set_editor_property("trigger_when_paused", True)      # Esc / P also closes the pause menu
E.save(acts["IA_SI_Pause"])
p = folder + "/IMC_SI"
imc = E.load(p) if E.exists(p) else tools.create_asset("IMC_SI", folder, unreal.InputMappingContext, unreal.InputMappingContext_Factory())
imc.unmap_all()
def key(n):
    k = unreal.Key()
    k.set_editor_property("key_name", n)
    return k
binds = {
    "IA_SI_Interact": ["E", "F", "Gamepad_FaceButton_Left"],
    "IA_SI_Advance": ["SpaceBar", "Enter", "LeftMouseButton", "Gamepad_FaceButton_Bottom"],
    "IA_SI_Run": ["LeftShift", "Gamepad_RightTrigger"],
    "IA_SI_Pause": ["Escape", "P", "Gamepad_Special_Right"],
}
for a, keys in binds.items():
    for k in keys:
        imc.map_key(acts[a], key(k))
E.save(imc)
base = E.load("/Game/Input/IMC_Default")
names = [m for m in dir(base) if not m.startswith("_") and ("map" in m.lower())]
E.j({"imc": p, "imc_methods": names})
'''


def build(t):
    print(t.py(CODE))


if __name__ == "__main__":
    build(TB())
