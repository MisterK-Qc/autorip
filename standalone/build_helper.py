"""
AutoRip build helper - trouve les DLLs natives et lance PyInstaller.

Usage: venv\\Scripts\\python.exe build_helper.py
"""
import subprocess
import sys
from pathlib import Path


def find_dlls(package: str, pattern: str) -> list[Path]:
    """Retourne les DLLs correspondant a *pattern* dans le dossier du package."""
    try:
        import importlib
        mod = importlib.import_module(package)
        pkg_dir = Path(mod.__file__).parent
        # Chercher dans le dossier du package et ses sous-dossiers directs
        found = list(pkg_dir.glob(pattern)) + list(pkg_dir.glob(f"*/{pattern}"))
        return [p for p in found if p.is_file()]
    except ImportError:
        return []


pyinstaller = Path(sys.executable).parent / "pyinstaller.exe"
if not pyinstaller.exists():
    print(f"ERREUR : pyinstaller.exe introuvable dans {pyinstaller.parent}")
    sys.exit(1)

args: list[str] = [
    str(pyinstaller),
    "--onefile",
    "--windowed",
    "--name", "AutoRip",
    "--add-data", "templates;templates",   # templates HTML
    "--collect-all", "autorip_win",        # package Python + données
    "--collect-all", "soundfile",          # libsndfile + bindings
    "--collect-all", "mutagen",
]

# --- soundfile / libsndfile -------------------------------------
# soundfile bundle libsndfile dans _soundfile_data/ ou directement
sf_dlls = find_dlls("soundfile", "*.dll") + find_dlls("soundfile", "_soundfile_data/*.dll")
for dll in sf_dlls:
    dest = "_soundfile_data" if "_soundfile_data" in dll.parts else "."
    print(f"  + {dll.name:<35} -> {dest}")
    args += ["--add-binary", f"{dll};{dest}"]

if not sf_dlls:
    print("  ! libsndfile introuvable (soundfile peut ne pas fonctionner dans l'exe)")

# --- lameenc ----------------------------------------------------
lame_dlls = find_dlls("lameenc", "*.dll") + find_dlls("lameenc", "*.pyd")
for dll in lame_dlls:
    print(f"  + {dll.name:<35} -> .")
    args += ["--add-binary", f"{dll};."]

# --- main.py ----------------------------------------------------
args.append("main.py")

print()
print("Commande PyInstaller :")
for i, a in enumerate(args):
    prefix = "  " if i > 0 else "  "
    print(f"{prefix}{a}")
print()

result = subprocess.run(args)
sys.exit(result.returncode)
