function sc = build_scenario(cfg)
%BUILD_SCENARIO  9-gNB, 6-route urban street-canyon layout (2x2 four-way
%   intersections surrounded by 3x3 city blocks), standing in for the OSM
%   Bao'an Stadium scene in Fig. 1 of the paper (coordinates unpublished).
%
%   Every route starts in connected mode near its serving gNB, travels for
%   T_max = 40 s (~480 m at 12 m/s), and traverses 3 intersections with
%   combinations of straight, left-turn, and right-turn manoeuvres.
%   Route 6 traverses 3 intersections -> 3 handovers over 40 s (cf. Fig. 5).

B = cfg.blockLen;               % 140 m block spacing
w = cfg.roadWidth/2 + 2;        % building setback from road centre line
xs = [-B 0 B 2*B];
ys = [-B 0 B 2*B];

sc.xRoads = [0 B];
sc.yRoads = [0 B];
sc.xLim   = [-B 2*B];
sc.yLim   = [-B 2*B];

% ---- 9 solid building blocks (shrunk by road half-width + setback) ----
bld = [];
for i = 1:numel(xs)-1
    for j = 1:numel(ys)-1
        x0 = xs(i); x1 = xs(i+1); y0 = ys(j); y1 = ys(j+1);
        if ismember(x0, sc.xRoads), x0 = x0 + w; end
        if ismember(x1, sc.xRoads), x1 = x1 - w; end
        if ismember(y0, sc.yRoads), y0 = y0 + w; end
        if ismember(y1, sc.yRoads), y1 = y1 - w; end
        bld(end+1,:) = [x0 x1 y0 y1]; %#ok<AGROW>
    end
end
sc.buildings = bld;

% ---- 9 roadside gNBs at mixed heights & realistic non-uniform offsets ----
%      Columns: [x, y, z, panelBroadsideAzimuth(rad)]
o = cfg.roadWidth/2 + 1;
g = [ -0.52*B   -o     22    pi/2 ;   % 1: y=0 west   (rooftop, faces +y)
       0.51*B    o      8   -pi/2 ;   % 2: y=0 centre (street,  faces -y)
       1.52*B   -o     12    pi/2 ;   % 3: y=0 east   (low roof,faces +y)
      -0.50*B  B+o     10   -pi/2 ;   % 4: y=B west   (street,  faces -y)
       0.54*B  B-o     22    pi/2 ;   % 5: y=B centre (rooftop, faces +y)
       1.52*B  B+o      8   -pi/2 ;   % 6: y=B east   (street,  faces -y)
      -o     -0.48*B   10    0    ;   % 7: x=0 south  (street,  faces +x)
       o      0.42*B    8    pi   ;   % 8: x=0 centre (street,  faces -x)
      B-o     0.58*B   20    0   ];   % 9: x=B centre (rooftop, faces +x)
sc.gNB      = g(:,1:3);
sc.gNBpsi   = g(:,4);
sc.nG       = size(g,1);

% ---- Precompute 8-beam codebook (4 az x 2 el) in panel local angles ----
azSin = [-0.75 -0.25 0.25 0.75];
elSet = deg2rad([-8 -28]);
[AZ, EL] = meshgrid(asin(azSin), elSet);
sc.codebookAngles = [AZ(:).'; EL(:).'];
sc.codebookVecs   = upa_steering(AZ(:).', EL(:).', cfg.NgNB); % 16 x 8

% ---- 6 vehicular routes (each 3.5*B = 490 m -> 40 s, 3 intersections) ----
sc.routes = {
    [-0.55*B  0      ;  B  0 ;  B  B ;  1.95*B  B     ]   % R1: S, L, R (1->2->9->6)
    [-0.55*B  0      ;  0  0 ;  0  B ;  1.95*B  B     ]   % R2: L, R, S (1->8->5->6)
    [ 1.55*B  0      ;  B  0 ;  B  B ; -0.95*B  B     ]   % R3: R, L, S (3->9->5->4)
    [-0.55*B  B      ;  0  B ;  0  0 ;  1.95*B  0     ]   % R4: R, L, S (4->8->2->3)
    [ 0      -0.55*B ;  0  B ;  1.95*B  B             ]   % R5: S, R, S (7->8->5->6)
    [ 1.55*B  B      ;  B  B ;  B  0 ;  0  0 ; 0 -0.95*B] % R6: L, R, L (6->9->2->7)
    };
sc.nR = numel(sc.routes);
end
