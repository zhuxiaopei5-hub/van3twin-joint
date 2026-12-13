function a = upa_steering(az, el, N)
%UPA_STEERING  Vectorised unit-norm UPA steering vector, paper Eq. (3).
%   az, el : 1 x K azimuth and elevation angles (rad)
%   N      : [Nx Ny] array dimensions
%   a      : (Nx*Ny) x K matrix, matching kron(ax(:,k), ay(:,k))/sqrt(Nx*Ny)
az = reshape(az, 1, []);
el = reshape(el, 1, []);
K  = numel(az);
nx = (0:N(1)-1).';
ny = (0:N(2)-1).';
ax = exp(1j * pi * nx * (sin(az) .* cos(el)));          % Nx x K
ay = exp(1j * pi * ny * sin(el));                       % Ny x K
% kron(ax(:,k), ay(:,k)) without loop: Ny varies fastest
a  = reshape(reshape(ay, N(2), 1, K) .* reshape(ax, 1, N(1), K), N(1)*N(2), K) ...
     / sqrt(N(1)*N(2));
end
