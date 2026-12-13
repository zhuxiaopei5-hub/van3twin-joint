function rays = osm_raytrace_demo(osmFile, showViewer)
%OSM_RAYTRACE_DEMO  Load exported Bao'an Stadium OpenStreetMap 3D buildings
%   and run 35 GHz SBR ray tracing with Communications Toolbox.
%
%   Usage:
%     rays = osm_raytrace_demo('data/baoan.osm')         % with 3D Site Viewer
%     rays = osm_raytrace_demo('data/baoan.osm', false)  % headless batch mode
root = fileparts(fileparts(mfilename('fullpath')));
if nargin < 1 || isempty(osmFile)
    osmFile = fullfile(root, 'data', 'baoan.osm');
end
if nargin < 2, showViewer = true; end

if ~exist(osmFile, 'file')
    fprintf('[osm_raytrace_demo] %s not found.\n', osmFile);
    fprintf('  Export ~700m x 700m around Bao''an Stadium (22.5605N, 113.8761E) from\n');
    fprintf('  https://www.openstreetmap.org/#map=16/22.5605/113.8780 and save to data/baoan.osm\n');
    rays = {};
    return;
end

% Read <bounds> from the .osm XML so gNBs land inside the exported area
txt = fileread(osmFile);
tok = regexp(txt, '<bounds[^>]*minlat="([^"]+)"[^>]*minlon="([^"]+)"[^>]*maxlat="([^"]+)"[^>]*maxlon="([^"]+)"', 'tokens', 'once');
if ~isempty(tok)
    b = str2double(tok);                     % [minlat minlon maxlat maxlon]
    lat0 = 0.5*(b(1)+b(3));
    lon0 = 0.5*(b(2)+b(4));
    sLat = 0.28*(b(3)-b(1));
    sLon = 0.28*(b(4)-b(2));
else
    lat0 = 22.5605; lon0 = 113.8780; sLat = 0.0018; sLon = 0.0018;
end

viewer = [];
if showViewer
    viewer = siteviewer('Buildings', osmFile, 'Basemap', 'topographic');
end

% 9 roadside gNBs across the exported street grid (mixed street/rooftop heights)
dLat = [-sLat,  0,     sLat, -sLat,  0,    sLat, -0.5*sLat, 0.5*sLat, 0.5*sLat];
dLon = [-sLon, -sLon, -sLon,  sLon,  sLon, sLon,  0,        0,        1.3*sLon];
hG   = [22 8 12 10 22 8 10 8 20];

txs = txsite('Name', compose("gNB-%d", 1:9), ...
    'Latitude', lat0 + dLat, 'Longitude', lon0 + dLon, ...
    'AntennaHeight', hG, 'TransmitterFrequency', 35e9, 'TransmitterPower', 0.224);
rx  = rxsite('Latitude', lat0, 'Longitude', lon0 - 0.3*sLon, 'AntennaHeight', 1.5);

if showViewer
    pm = propagationModel('raytracing', 'Method', 'sbr', 'MaxNumReflections', 2);
    rays = raytrace(txs, rx, pm);
else
    pm = propagationModel('raytracing', 'Method', 'sbr', 'MaxNumReflections', 2, ...
        'BuildingsMaterial', 'concrete', 'TerrainMaterial', 'concrete');
    viewer = siteviewer('Buildings', osmFile, 'Visible', 'off');
    rays = raytrace(txs, rx, pm);
end

fprintf('[osm_raytrace_demo] Center (%.5f, %.5f) | Traced %d gNB links at 35 GHz:\n', lat0, lon0, numel(rays));
for g = 1:numel(rays)
    nR = numel(rays{g});
    hasLos = false;
    if nR > 0, hasLos = any([rays{g}.LineOfSight]); end
    fprintf('  gNB-%d (%2dm): %2d rays (LoS = %d)\n', g, hG(g), nR, hasLos);
end
if ~isempty(viewer) && isvalid(viewer) && ~showViewer
    close(viewer);
end
end
