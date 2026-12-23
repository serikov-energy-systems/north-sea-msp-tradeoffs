#!/usr/bin/env bash
# Open data for the eastern North Sea (3-9 E, 54-58 N). Files that exist are kept. About 80 MB.
set -euo pipefail
cd "$(dirname "$0")/../data/raw"
get() { [ -s "$1" ] && { echo "kept $1"; return; }; curl -fsS --retry 4 --retry-delay 5 -m 280 -o "$1.part" "$2" && mv "$1.part" "$1" && echo "$1 $(wc -c < "$1")"; }
W='https://ows.emodnet-humanactivities.eu/wfs?service=WFS&version=2.0.0&request=GetFeature&outputFormat=application/json&typeNames=emodnet:'
B='&bbox=54,3,58,9,urn:ogc:def:crs:EPSG::4326'
for l in windfarmspoly mspzoningpoly militaryareaspoly natura2000areas; do get $l.json "$W$l$B"; done
for l in fishingbeamtrawls fishingbottomottertrawls; do get $l.json "$W$l$B"; done
get eez.json "https://geo.vliz.be/geoserver/MarineRegions/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=MarineRegions:eez&outputFormat=application/json&cql_filter=iso_ter1%20IN%20('DEU','NLD','DNK')%20AND%20pol_type='200NM'"
get depth.tif 'https://ows.emodnet-bathymetry.eu/wcs?service=WCS&version=2.0.1&request=GetCoverage&coverageId=emodnet__mean&format=image/tiff&subset=Lat(54,58)&subset=Long(3,9)&scalefactor=0.1'
get dea_generation.xlsx https://ens.dk/media/8615/download
get dea_offshore.pdf https://ens.dk/media/6572/download
# land south and east of the window, for the distance to the shore
D='https://ows.emodnet-bathymetry.eu/wcs?service=WCS&version=2.0.1&request=GetCoverage&coverageId=emodnet__mean&format=image/tiff&scalefactor=0.1'
get depth_south.tif "$D&subset=Lat(52.5,54)&subset=Long(3,9)"
get depth_east.tif "$D&subset=Lat(54,58)&subset=Long(9,10)"
