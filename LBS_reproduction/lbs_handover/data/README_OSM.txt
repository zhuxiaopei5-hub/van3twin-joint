How to add real OpenStreetMap 3D buildings for Bao'an Stadium (optional):
1. Open https://www.openstreetmap.org/#map=16/22.5562/113.8842
2. Click "Export" -> "Manually select a different area" (~600 m x 600 m around Bao'an Stadium).
3. Save the downloaded file here as:
   /home/zxp/.gemini/antigravity/scratch/lbs_handover/data/baoan.osm
4. In MATLAB, run:
   addpath('L3_link');
   rays = osm_raytrace_demo('data/baoan.osm');
