MACRO = '''
from qgis.PyQt.QtCore import QTimer
from qgis.core import QgsSettings
from qgis.utils import iface


def openProject():
    settings = QgsSettings()
    settings.setValue("/Map/identifyMode", 1)
    settings.setValue("/Map/identifyAutoFeatureForm", True)
    settings.setValue("/Map/searchRadiusMM", 4)

    def use_identify():
        iface.actionIdentify().trigger()

    use_identify()
    QTimer.singleShot(1500, use_identify)


def saveProject():
    pass


def closeProject():
    pass
'''


def add_viewer_macro(project):
    project.writeEntry("Macros", "/pythonCode", MACRO)