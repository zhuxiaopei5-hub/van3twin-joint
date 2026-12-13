function out = imm_ekf(cmd, varargin)
%IMM_EKF  Four-state Cartesian coordinated-turn adaptation of Sec. IV-C.
%   Uses closed-form Jacobians G and H for speed.
switch cmd
    case 'init'
        X0 = varargin{1}; P0 = varargin{2}; cfg = varargin{3};
        out.x = repmat(X0(:), 1, 3);             % 4 x 3
        out.P = repmat(P0, [1 1 3]);             % 4 x 4 x 3
        out.p = cfg.imm.p0(:);
        T = cfg.dT; Gq = [T^2/2 0; 0 T^2/2; T 0; 0 T];
        out.Q = Gq * Gq.';
    case 'reset_prob'
        out = varargin{1}; cfg = varargin{2};
        out.p = cfg.imm.p0(:);
    case 'predict'
        imm = varargin{1}; cfg = varargin{2};
        Xp = zeros(4,1);
        for m = 1:3
            Xp = Xp + imm.p(m) * fmodel(imm.x(:,m), m, cfg);
        end
        out = Xp;
    case 'model'
        [xn,G] = fmodel(varargin{1},varargin{2},varargin{3});
        out = {xn,G};
    case 'measurement'
        [z,H] = hmeas(varargin{1},varargin{2},varargin{3});
        out = {z,H};
    case 'step'
        [imm, Z, R, g, cfg, upd] = varargin{:};
        Pi = imm_transition(cfg); Ni = size(Z,2);
        xs = imm.x; Ps = imm.P;
        if cfg.imm.mixing
            c = Pi.' * imm.p;
            for m = 1:3
                mu = (Pi(:,m) .* imm.p) / c(m);
                x0 = imm.x * mu;
                P0 = zeros(4);
                for k = 1:3
                    dx = imm.x(:,k) - x0;
                    P0 = P0 + mu(k) * (imm.P(:,:,k) + dx*dx.');
                end
                xs(:,m) = x0; Ps(:,:,m) = P0;
            end
        end
        prior = Pi.' * imm.p;
        Xm = zeros(4, Ni, 3);
        logL = zeros(3, Ni);
        I4 = eye(4);
        twoPi4 = (2*pi)^4;
        for m = 1:3
            [xp, G] = fmodel(xs(:,m), m, cfg);
            T = cfg.dT; Gq = [T^2/2 0; 0 T^2/2; T 0; 0 T];
            Q = Gq*Gq.' * cfg.tracking.accelStd^2;
            Pp = G * Ps(:,:,m) * G.' + Q;
            [zp, H] = hmeas(xp, g, cfg);
            HPp = H * Pp;
            HPpHt = HPp * H.';
            Pacc = zeros(4);
            for i = 1:Ni
                r = Z(:,i) - zp;
                r(1) = atan2(sin(r(1)), cos(r(1)));
                S = HPpHt + R(:,:,i);
                K = (Pp * H.') / S;
                Xm(:,i,m) = xp + K * r;
                A = I4-K*H;
                Pacc = Pacc + A*Pp*A.' + K*R(:,:,i)*K.';
                logL(m,i) = -0.5*(r.' * (S \ r)) - 0.5*log(max(twoPi4*det(S), 1e-300));
            end
            imm.x(:,m)   = mean(Xm(:,:,m), 2);
            imm.P(:,:,m) = Pacc / Ni;
        end
        pI = zeros(3, Ni);
        if upd
            lprior = log(prior + 1e-300);
            for i = 1:Ni
                lw = lprior + logL(:,i);
                lw = lw - max(lw); w = exp(lw);
                pI(:,i) = w / sum(w);
            end
        else
            pI = repmat(imm.p, 1, Ni);
        end
        Xc = zeros(4, Ni);
        for m = 1:3
            Xc = Xc + Xm(:,:,m) .* pI(m,:);
        end
        imm.p = mean(pI, 2);
        out = {imm, Xc, pI};
end
end

function [xn, G] = fmodel(x, m, cfg)
T = cfg.dT;
if m == 1
    xn = [x(1)+x(3)*T; x(2)+x(4)*T; x(3); x(4)];
    G  = [1 0 T 0; 0 1 0 T; 0 0 1 0; 0 0 0 1];
    return;
end
vx = x(3); vy = x(4);
speed = hypot(vx, vy);
sp = max(speed, 0.2);
sgn = 1; if m == 3, sgn = -1; end
w  = sgn * sp / cfg.imm.turnRadius;
wt = w * T; s = sin(wt); c = cos(wt);
xn = [x(1) + (s*vx - (1-c)*vy)/w;
      x(2) + ((1-c)*vx + s*vy)/w;
      c*vx - s*vy;
      s*vx + c*vy];
if nargout > 1
    % Exact Jacobian including dw/d(vx,vy)
    dwdvx = 0; dwdvy = 0;
    if speed > 0.2
        dwdvx = sgn * vx / (sp * cfg.imm.turnRadius);
        dwdvy = sgn * vy / (sp * cfg.imm.turnRadius);
    end
    df1dw = ((c*T*vx - s*T*vy)*w - (s*vx - (1-c)*vy)) / (w^2);
    df2dw = ((s*T*vx + c*T*vy)*w - ((1-c)*vx + s*vy)) / (w^2);
    df3dw = (-s*vx - c*vy)*T;
    df4dw = ( c*vx - s*vy)*T;
    G = [1, 0, s/w + df1dw*dwdvx,     -(1-c)/w + df1dw*dwdvy;
         0, 1, (1-c)/w + df2dw*dwdvx,  s/w + df2dw*dwdvy;
         0, 0, c + df3dw*dwdvx,       -s + df3dw*dwdvy;
         0, 0, s + df4dw*dwdvx,        c + df4dw*dwdvy];
end
end

function [z, H] = hmeas(x, g, cfg)
rx = x(1) - g(1); ry = x(2) - g(2); rz = cfg.hUE - g(3);
vx = x(3); vy = x(4);
rho2 = max(rx^2 + ry^2, 1e-6); rho = sqrt(rho2);
d2   = rho2 + rz^2; d = sqrt(d2);
vrNum = vx*rx + vy*ry;
z = [atan2(ry, rx); asin(rz/d); d; -vrNum/d];
if nargout > 1
    d3 = d2 * d;
    H = [-ry/rho2,               rx/rho2,               0,      0;
         -rx*rz/(d2*rho),       -ry*rz/(d2*rho),        0,      0;
          rx/d,                  ry/d,                  0,      0;
         -vx/d + vrNum*rx/d3,   -vy/d + vrNum*ry/d3,  -rx/d,  -ry/d];
end
end
