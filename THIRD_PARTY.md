# Third-party notices and media

The MIT licence covers the original RYUO Studio code, documentation and original procedural artwork. It does not relicense ASUS/NVIDIA/Google/Microsoft software, Valve characters or other third-party material.

| Material | Attribution and terms |
| --- | --- |
| ASUS cooler firmware, kernel, panel drivers and ASUS InfoHub | ASUS and its licensors. A full ASUS firmware image and ASUS source code are not distributed here. The installer reads the owner's exact compatible base and applies the original receiver delta locally. The vendor portions retain their existing terms. |
| NVIDIA graphics driver and NVAPI/NVML runtime | NVIDIA. These drivers are not bundled; Studio uses the installed driver interfaces. |
| Android platform-tools and signed Google USB driver | Google/Android, obtained from the official Android developer site. Not bundled. Follow their download and licence terms. |
| Windows Python runtime | Python Software Foundation and the licences in the compiled package's `licenses` folder. Python3.12.10 is bundled privately with the Windows application. |
| Microsoft WebView2 SDK/runtime | Microsoft. SDK notices are in the Windows package's `licenses` folder. The separately installed Evergreen runtime keeps Microsoft's terms. |
| Earth surface texture | NASA Blue Marble, courtesy of Reto Stockli (NASA/GSFC), NASA Earth Observatory. [Original image and attribution](https://science.nasa.gov/svs/blue-marble-a-seamless-image-mosaic-of-the-earth-wms/). See `studio/artwork/textures/SOURCES.json`. No NASA endorsement is implied. |
| Encoded character fan videos, `studio/ui/backgrounds/*.webm` | Game characters, textures and trademarks belong to Valve and their respective owners. These rendered, silent fan videos are **outside MIT**, are supplied free for noncommercial viewing, and must not be sold or sublicensed under MIT. See the [Valve Video Policy](https://store.steampowered.com/video_policy/). That policy covers Valve content only. No raw game model, extracted texture, game archive, music or voice asset is distributed. |
| Real-cooler demonstration GIFs, `docs/images/*-demo.gif` | Owner-supplied recordings shared with permission for project documentation. Weather location details are blurred and audio is omitted. Depicted game characters, artwork, application interfaces and trademarks retain their owners' terms; the code's MIT licence does not relicense those materials. |
| FFmpeg/FFprobe | Separate tools required for importing/transcoding media; not bundled. Their respective build licences apply. |
| Blender, SourceIO, Source2 Viewer | Optional local character-rendering tools; not bundled with the application. Their own licences apply. SourceIO/Blender are not runtime dependencies. |
| Optional Linux `astral-hwmon` driver | [ksokolowski/astral-hwmon](https://github.com/ksokolowski/astral-hwmon), GPL-2.0-only, separate and not bundled. The native sensor protocol/hwmon reference was commit538e6dae. Studio does not install or sign a kernel module. |

The 30 original background presets are listed separately in `studio/ui/presets/catalog.json`; their shader/rendering source is under `studio/artwork`. Game-inspired procedural scenes and rendered game-character fan videos are distinct collections. Users are responsible for rights to media they import or publish. ASUS, ROG, NVIDIA, Steam and game names identify compatibility/content; this project is independent and has no claimed vendor endorsement.
