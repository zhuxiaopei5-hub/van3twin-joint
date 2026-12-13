function traj = route_trajectory(wp, cfg, R)
%ROUTE_TRAJECTORY  Constant-speed trajectory along waypoints with circular
%   fillets of radius R at each corner.
%   traj.eval(t) -> [pos(2x1), vel(2x1), heading]
%   traj.T       -> duration (capped at cfg.Tsim)
if nargin < 3, R = 10; end
v = cfg.speed;

% build segments: each row {type, data, length}
segs = {};
P = wp;
n = size(P,1);
cur = P(1,:);
for k = 2:n-1
    a = P(k-1,:); b = P(k,:); c = P(k+1,:);
    u1 = (b-a)/norm(b-a); u2 = (c-b)/norm(c-b);
    cr = u1(1)*u2(2) - u1(2)*u2(1);           % +1 left, -1 right
    if abs(cr) < 1e-9
        continue;                              % collinear, no fillet
    end
    phi = acos(max(-1,min(1,dot(u1,u2))));     % turning angle
    tlen = R*tan(phi/2);
    p1 = b - u1*tlen;                          % start of arc
    segs(end+1,:) = {'L', [cur; p1], norm(p1-cur)}; %#ok<AGROW>
    nrm = sign(cr)*[-u1(2) u1(1)];             % towards centre
    ctr = p1 + R*nrm;
    a0 = atan2(p1(2)-ctr(2), p1(1)-ctr(1));
    segs(end+1,:) = {'A', [ctr a0 sign(cr)*phi], R*phi}; %#ok<AGROW>
    cur = b + u2*tlen;
end
segs(end+1,:) = {'L', [cur; P(end,:)], norm(P(end,:)-cur)};

L = cumsum([0; cell2mat(segs(:,3))]);
traj.length = L(end);
traj.T = min(cfg.Tsim, L(end)/v);
traj.segs = segs;
traj.eval = @(t) evalTraj(t, segs, L, v, R);
end

function [p, vel, hd] = evalTraj(t, segs, L, v, R)
s = min(max(t*v, 0), L(end) - 1e-9);
k = find(L <= s, 1, 'last'); k = min(k, size(segs,1));
ds = s - L(k);
switch segs{k,1}
    case 'L'
        e = segs{k,2}; u = (e(2,:)-e(1,:))/norm(e(2,:)-e(1,:));
        p = e(1,:) + u*ds; d = u;
    case 'A'
        q = segs{k,2}; ctr = q(1:2); a0 = q(3); dirn = sign(q(4));
        a = a0 + dirn*ds/R;
        p = ctr + R*[cos(a) sin(a)];
        d = dirn*[-sin(a) cos(a)];
end
p = p(:); vel = v*d(:); hd = atan2(d(2), d(1));
end
