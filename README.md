# ReelStudio AI 1.0 prototype
Windows 11 x64. No AI features yet. Source preview only; edits appear in exported MP4. Single ordered video track; no transitions, rotation, music overlays or live effects preview yet. Fill is center crop, not subject tracking. 4K is output sizing, not AI upscaling. Export progress advances per clip. No cancellation. Projects reference original files, so keep them in place. Portable folder must remain intact.

## Build without installing Python
Create a private GitHub repository. Upload main.py, engine.py, requirements.txt and README.md to its root. Create a file named `.github/workflows/build.yml` using Add file > Create new file, paste the supplied workflow and commit. In Actions choose Build Windows portable app > Run workflow. Download ReelStudioAI-Windows artifact from the completed run, extract all files, launch ReelStudioAI.exe. Keep the _internal folder beside it. GitHub usage limits apply. Unsigned builds may trigger Windows warnings; verify the source and build before running.

## Use
Import videos, select a clip, play/pause or seek. Set IN/OUT or enter seconds and click Apply clip changes. Split at playhead uses source time. Reorder or remove clips. Choose export aspect, resolution, Fit (black padding) or Fill (center crop), and global filter. Export MP4 merges clips in order. Save project as JSON. Original media is not modified. Test on short clips first.

## Development
Python 3.12, pip install -r requirements.txt, FFmpeg and FFprobe on PATH (or bin/ on Windows), python main.py. The workflow downloads an unpinned FFmpeg release; review its provenance and licensing before distributing. FFmpeg build includes GPL components; PySide6 and other dependencies have their own license obligations. This is a personal-use prototype, not a distribution-ready package. Windows build and GUI require testing on Windows.
