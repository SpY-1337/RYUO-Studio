"""Only an applied show overrides defaults; games and private previews are separate."""
from .show_composer import empty_catalog

class ProgramBackgrounds:
    def __init__(self,bundled,composer,settings,presets=None):
        self.bundled=bundled;self.composer=composer;self.settings=settings;self.presets=presets;self.slots=bundled.slots
    def manifest(self,runtime=None):
        result=self.bundled.manifest(runtime)
        try:program=self.composer.catalog(self.settings.snapshot()['settings']['scene'],runtime)
        except (ValueError,OSError):return result
        if program['clips']:
            scenes={c['scene'] for c in program['clips']};result['clips']=[c for c in result['clips'] if c['scene'] not in scenes]+program['clips']
        return result
    def lookup(self,runtime=None):return self.bundled.manifest(runtime)
    def preview(self,scene,program=None,preset=None):
        if (program is None)==(preset is None):raise ValueError('Choose one prepared show or preset')
        if program is not None:return self.composer.catalog(scene,preview=program)
        if self.presets is None:raise ValueError('Preset collection is unavailable')
        return self.presets.preview(preset,scene)
    def open(self,path):
        for library in (self.composer,self.bundled,self.presets):
            if library is None:continue
            try:return library.open(path)
            except (ValueError,OSError):pass
        raise ValueError('Background is unavailable')
