function rt = precompute_osm_raytrace(sc, cfg, cacheFile)
%PRECOMPUTE_OSM_RAYTRACE  Trace 35 GHz 3D SBR + diffraction rays in
%   data/baoan.osm from all 9 roadside gNBs to sampled positions along all
%   6 vehicular routes, and cache the parsed multi-ray structs.

if nargin >= 3 && ~isempty(cacheFile) && exist(cacheFile, 'file')
    S = load(cacheFile); rt = S.rt;
    return;
end

tStart = tic;
% Collect unique sampled trajectory points (~3 m spacing) across all 6 routes
ds = 3.0;
pts = zeros(0, 2);
routeIdx = cell(sc.nR, 1);
routeS   = cell(sc.nR, 1);

for r = 1:sc.nR
    tr = route_trajectory(sc.routes{r}, cfg, cfg.imm.turnRadius);
    nS = max(2, ceil(tr.T * cfg.speed / ds) + 1);
    tGrid = linspace(0, tr.T, nS);
    idx = zeros(1, nS);
    for k = 1:nS
        pk = tr.eval(tGrid(k)).';
        if isempty(pts)
            pts(1,:) = pk; idx(k) = 1;
        else
            [dmin, j] = min(hypot(pts(:,1)-pk(1), pts(:,2)-pk(2)));
            if dmin < 0.75
                idx(k) = j;
            else
                pts(end+1,:) = pk; %#ok<AGROW>
                idx(k) = size(pts,1);
            end
        end
    end
    routeIdx{r} = idx;
    routeS{r}   = tGrid;
end

nP = size(pts, 1);
rxLat = sc.lat0 + pts(:,2) / sc.mlat;
rxLon = sc.lon0 + pts(:,1) / sc.mlon;

fprintf('[OSM Raytrace] Tracing 9 gNBs x %d unique route points at 35 GHz in %s...\n', nP, sc.osmFile);
viewer = siteviewer('Buildings', sc.osmFile, 'Visible', 'off');
txs = txsite('Name', compose("gNB-%d", 1:sc.nG), ...
    'Latitude', sc.gLat.', 'Longitude', sc.gLon.', ...
    'AntennaHeight', sc.gNB(:,3).', ...
    'TransmitterFrequency', cfg.fc);
rxs = rxsite('Latitude', rxLat.', 'Longitude', rxLon.', 'AntennaHeight', cfg.hUE);

pm = propagationModel('raytracing', 'Method', 'sbr', ...
    'MaxNumReflections', 2, 'MaxNumDiffractions', 1, ...
    'BuildingsMaterial', 'concrete', 'TerrainMaterial', 'concrete');
rays = raytrace(txs, rxs, pm);
if isvalid(viewer), close(viewer); end

% Convert comm.Ray objects into compact numeric struct array (nG x nP)
links = repmat(struct('los',false,'nRays',0,'pl_dB',[],'ph',[],'aod',[],'aoa',[]), sc.nG, nP);
checkedConv = false;
for g = 1:sc.nG
    for p = 1:nP
        R = rays{g, p};
        if isempty(R), continue; end
        links(g,p).nRays = numel(R);
        links(g,p).los   = any([R.LineOfSight]);
        links(g,p).pl_dB = [R.PathLoss];               % 1 x K
        links(g,p).ph    = [R.PhaseShift];             % 1 x K (rad)
        links(g,p).aod   = deg2rad([R.AngleOfDeparture]); % 2 x K [az; el] ENU rad
        links(g,p).aoa   = deg2rad([R.AngleOfArrival]);   % 2 x K [az; el] ENU rad
        if ~checkedConv && R(1).LineOfSight
            azGeo = atan2(pts(p,2)-sc.gNB(g,2), pts(p,1)-sc.gNB(g,1));
            azErr = rad2deg(abs(atan2(sin(links(g,p).aod(1,1)-azGeo), cos(links(g,p).aod(1,1)-azGeo))));
            fprintf('[OSM Raytrace] Angle convention check (ray AoD vs ENU atan2): err = %.2f deg\n', azErr);
            checkedConv = true;
        end
    end
end

rt.pts      = pts;
rt.links    = links;
rt.routeIdx = routeIdx;
rt.routeT   = routeS;
rt.elapsed  = toc(tStart);
fprintf('[OSM Raytrace] Completed in %.1f s (LoS fraction across all pairs = %.2f).\n', ...
    rt.elapsed, mean([links.los]));

if nargin >= 3 && ~isempty(cacheFile)
    save(cacheFile, 'rt');
end
end
