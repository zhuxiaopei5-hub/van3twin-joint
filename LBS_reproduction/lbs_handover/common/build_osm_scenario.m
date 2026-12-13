function sc = build_osm_scenario(cfg)
%BUILD_OSM_SCENARIO  Real Shenzhen Bao'an Stadium OpenStreetMap scenario
%   extracted from data/baoan.osm (Xinhu Rd, Yu'an 1st Rd, Jinlan Rd,
%   Chuanghui Rd, flanked by Bao'an Stadium, Gymnasium, Civic Plaza, and
%   29-32 story residential high-rise towers), matching Fig. 1 of the paper.

root = fileparts(fileparts(mfilename('fullpath')));
mapJson = fullfile(root, 'data', 'baoan_map2d.json');
osmFile = fullfile(root, 'data', 'baoan.osm');
if ~exist(osmFile, 'file')
    error('build_osm_scenario:MissingOSM', '%s not found.', osmFile);
end

M = jsondecode(fileread(mapJson));
sc.isOSM   = true;
sc.osmFile = osmFile;
sc.map2d   = M;
sc.lat0    = M.lat0;
sc.lon0    = M.lon0;
sc.mlat    = M.mlat;
sc.mlon    = M.mlon;

% Key real road intersections in local ENU metres wrt (lat0, lon0):
S0 = [302.0, -160.0];   % Xinhu Rd SE start (already connected to s-gNB 1)
I1 = [234.3,  -89.3];   % Int 1: Xinhu Rd x Jinlan Rd
E1 = [371.2,   39.5];   % Jinlan Rd NE (between 31-story towers) -> Route 1
I2 = [117.2,   30.0];   % Int 2: Xinhu Rd x Yu'an 1st Rd (Bao'an Stadium corner)
E2 = [ -8.0,  158.0];   % Xinhu Rd NW (alongside Bao'an Stadium) -> Route 2
E3 = [ -5.0,  -85.0];   % Yu'an 1st Rd SW (Stadium south) -> Route 3
I3 = [253.8,  160.3];   % Int 3: Yu'an 1st Rd x Chuanghui Rd
E4 = [180.0,  235.0];   % NW avenue beside Gymnasium -> Route 4
E5 = [382.0,  280.0];   % Yu'an 1st Rd NE -> Route 5
E6 = [371.2,   39.5];   % Chuanghui Rd SE (high-rise canyon) -> Route 6

% 6 branching routes from common connected start S0 (cf. Fig. 1(b), varying durations)
sc.routes = {
    [S0; I1; E1]            % Route 1: Right at Int 1 (1 intersection)
    [S0; I1; I2; E2]        % Route 2: Straight, Straight (2 intersections)
    [S0; I1; I2; E3]        % Route 3: Straight, Left (2 intersections)
    [S0; I1; I2; I3; E4]    % Route 4: Straight, Right, Left (3 intersections)
    [S0; I1; I2; I3; E5]    % Route 5: Straight, Right, Straight (3 intersections)
    [S0; I1; I2; I3; E6]    % Route 6: Straight, Right, Right (3 intersections -> 3 HOs)
    };
sc.nR = numel(sc.routes);

% 9 roadside gNBs (one per road branch, mixed street-level 8-12 m & rooftop 20-22 m)
specs = {
    S0, I1, 0.22, -7.5, 20   % gNB 1: Xinhu Rd SE (serving at t=0, rooftop)
    I1, E1, 0.52, -7.5,  8   % gNB 2: Jinlan Rd NE (street-level inside 31F canyon, Route 1)
    I1, I2, 0.46, -7.5,  8   % gNB 3: Xinhu Rd mid (street-level beside 1B/Yonghua towers)
    I2, E2, 0.52,  7.5, 12   % gNB 4: Xinhu Rd NW (Route 2)
    I2, E3, 0.52, -7.5, 10   % gNB 5: Yu'an 1st Rd SW (Route 3)
    I2, I3, 0.50,  7.5,  8   % gNB 6: Yu'an 1st Rd mid (street-level beside 1C/Haigebao)
    I3, E4, 0.55,  7.5, 10   % gNB 7: Gymnasium NW avenue (Route 4)
    I3, E5, 0.56, -7.5, 22   % gNB 8: Yu'an 1st Rd NE (rooftop, Route 5)
    I3, E6, 0.48, -7.5, 12   % gNB 9: Chuanghui Rd SE (beside 1D/Haigebao, Route 6)
    };

nG = size(specs, 1);
gNB = zeros(nG, 3); psi = zeros(nG, 1);
gLat = zeros(nG, 1); gLon = zeros(nG, 1);
for g = 1:nG
    [gx, gy, gp] = placeRoadside(specs{g,1}, specs{g,2}, specs{g,3}, specs{g,4});
    gNB(g,:) = [gx, gy, specs{g,5}];
    psi(g)   = gp;
    gLat(g)  = sc.lat0 + gy / sc.mlat;
    gLon(g)  = sc.lon0 + gx / sc.mlon;
end
sc.gNB    = gNB;
sc.gNBpsi = psi;
sc.gLat   = gLat;
sc.gLon   = gLon;
sc.nG     = nG;
sc.xLim   = [-180 410];
sc.yLim   = [-240 360];

% 8-beam codebook (4 az x 2 el) in panel local angles
azSin = [-0.75 -0.25 0.25 0.75];
elSet = deg2rad([-8 -28]);
[AZ, EL] = meshgrid(asin(azSin), elSet);
sc.codebookAngles = [AZ(:).'; EL(:).'];
sc.codebookVecs   = upa_steering(AZ(:).', EL(:).', cfg.NgNB);
end

function [gx, gy, psi] = placeRoadside(pA, pB, frac, off)
u = (pB - pA); L = norm(u); u = u / L;
n = [-u(2), u(1)];
p = pA + frac*L*u + off*n;
gx = p(1); gy = p(2);
psi = atan2(-off*n(2), -off*n(1));
end
