function los = los2d(p1, p2, bld)
%LOS2D  True if the 2-D segment p1-p2 does not cross any building rectangle.
%   bld : Nx4 [xmin xmax ymin ymax]. Heights are ignored (street-canyon assumption).
los = true;
d = p2(:) - p1(:);
for k = 1:size(bld,1)
    % Liang-Barsky clipping of the segment against the rectangle
    t0 = 0; t1 = 1;
    pp = [-d(1), d(1), -d(2), d(2)];
    qq = [p1(1)-bld(k,1), bld(k,2)-p1(1), p1(2)-bld(k,3), bld(k,4)-p1(2)];
    hit = true;
    for i = 1:4
        if abs(pp(i)) < 1e-12
            if qq(i) < 0, hit = false; break; end
        else
            r = qq(i)/pp(i);
            if pp(i) < 0, t0 = max(t0, r); else, t1 = min(t1, r); end
            if t0 > t1, hit = false; break; end
        end
    end
    if hit && (t1 - t0) > 1e-6
        los = false; return;
    end
end
end
