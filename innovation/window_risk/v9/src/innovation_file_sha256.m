function hash=innovation_file_sha256(path)
q=char(39);escaped=strrep(path,q,[q char(34) q char(34) q]);
[status,value]=system(['sha256sum -- ' q escaped q]);
assert(status==0 && numel(value)>=64,'lbs:Fingerprint','Could not fingerprint artifact');hash=value(1:64);
end
