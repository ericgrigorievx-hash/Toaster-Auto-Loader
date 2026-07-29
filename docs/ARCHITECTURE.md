# Architecture

- `pge/ui/application.py`: single desktop interface and workflow orchestration.
- `pge/models.py`: portable project data model.
- `pge/detection.py`: filename/folder/extension heuristics.
- `pge/manifest.py`: Toaster's Reskin Loader manifest generation.
- `pge/validation.py`: independent validation engine.
- `pge/project_service.py`: project persistence, build, local install and ZIP export.
- `pge/discovery.py`: Windows Steam/Puck discovery.
- `pge/steamcmd.py`: SteamCMD download and Workshop publication.
- `pge/vdf.py`: escaped Valve Data Format serializer.

The UI never executes imported content. All published paths are generated under controlled project directories. Local installation uses staging and backup folders to avoid partially written packs.
