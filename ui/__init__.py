"""SpeS frontend: the Yörünge interface lives in ``ui.yorunge``.

Every resource is a Python module, not a data file, so a PyInstaller build that imports
``gui`` picks it up through normal import analysis; ``SpeS.spec`` lists data files explicitly.
"""
