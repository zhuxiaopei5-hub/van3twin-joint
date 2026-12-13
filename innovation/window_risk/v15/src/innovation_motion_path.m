function [positions,spread]=innovation_motion_path(st,times)
times=times(:).';omega=0;if isfield(st,'turnRate'),omega=st.turnRate;end
if abs(omega)<1e-8,positions=st.position+st.velocity*times;
else
 a=sin(omega*times)/omega;b=(1-cos(omega*times))/omega;
 positions=st.position+[st.velocity(1)*a-st.velocity(2)*b;st.velocity(1)*b+st.velocity(2)*a];
end
spread=zeros(size(times));
if isfield(st,'positionStd')
 spread=sqrt(st.positionStd^2+(st.velocityStd*times).^2+(.5*norm(st.velocity)*st.turnRateStd*times.^2).^2);
end
end
