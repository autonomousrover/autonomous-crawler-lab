#!/bin/zsh
export PYTHONPATH=/Applications/QGIS-final-4_2_3.app/Contents/Resources/python3.12:/Applications/QGIS-final-4_2_3.app/Contents/Resources/python3.12/lib-dynload:/Applications/QGIS-final-4_2_3.app/Contents/Resources/python3.12/site-packages
export PROJ_DATA=/Applications/QGIS-final-4_2_3.app/Contents/Resources/qgis/proj
export QT_QPA_PLATFORM=offscreen
export PYTHONDONTWRITEBYTECODE=1
export MPLCONFIGDIR=/private/tmp/afton-terrain-source/matplotlib-cache
exec /Applications/QGIS-final-4_2_3.app/Contents/MacOS/python3.12 "$@"
