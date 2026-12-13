function out = kf_polar(cmd, varargin)
%KF_POLAR  Linear KF on [theta; phi; d; v] relative to the serving gNB,
%   paper Eq. (5)-(6) (distance-based HO).  v > 0 means approaching.
%   kf = kf_polar('init', z, cfg)            z: 4x1 first measurement
%   [kf, Xi] = kf_polar('step', kf, Z, R, cfg)
%       Z : 4xNi measurements of this block, R: 4x4xNi measurement covariances
%       Xi: 4xNi per-measurement estimates (paper: Upsilon_hat_{l,i})
%   pred = kf_polar('predict', kf, cfg)      one-step prediction (for beamforming)
switch cmd
    case 'init'
        z = varargin{1}; cfg = varargin{2};
        out.x = z(:);
        out.P = diag([deg2rad(1)^2, deg2rad(1)^2, 1, 1]);
        out.Q = Qs(cfg);
    case 'predict'
        kf = varargin{1}; cfg = varargin{2};
        out = F(cfg)*kf.x;
    case 'step'
        kf = varargin{1}; Z = varargin{2}; R = varargin{3}; cfg = varargin{4};
        Fm = F(cfg);
        xp = Fm*kf.x;
        Pp = Fm*kf.P*Fm' + kf.Q*(cfg.dT/cfg.tracking.referencePeriod);
        Ni = size(Z,2); Xi = zeros(4,Ni); Pacc = zeros(4);
        for i = 1:Ni
            r = Z(:,i) - xp; r(1) = angle(exp(1j*r(1)));
            S = Pp + R(:,:,i);
            K = Pp/S;
            Xi(:,i) = xp + K*r;
            A = eye(4)-K;
            Pacc = Pacc + A*Pp*A.' + K*R(:,:,i)*K.';
        end
        kf.x = mean(Xi,2); kf.x(1) = angle(mean(exp(1j*Xi(1,:))));
        kf.P = Pacc/Ni;
        out = {kf, Xi};
end
end

function Fm = F(cfg)
Fm = eye(4); Fm(3,4) = -cfg.dT;
end
function Q = Qs(~)
% [ASSUMED] process noise of the "generalised" model in Eq. (5)
Q = diag([deg2rad(1.5)^2, deg2rad(0.5)^2, 0.3^2, 0.6^2]);
end
