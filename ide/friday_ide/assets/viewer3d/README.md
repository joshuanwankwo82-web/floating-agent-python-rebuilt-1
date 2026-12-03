# Friday's 3D viewer page

`viewer3d.html` + its bundled libraries render the 3D models Friday's
IDE opens (Viewer3D.qml -> WebEngineView): GLB/glTF via GLTFLoader,
FBX via FBXLoader, OBJ via OBJLoader, with OrbitControls (drag orbit,
right-drag zoom, middle-drag pan), auto-centering/scaling, and the
first animation clip played when the model carries one.

Libraries: three.js r147 (MIT), fetched from unpkg.com and kept here
so the viewer works fully offline. Each file keeps its upstream
license header. `fflate.min.js` is FBXLoader's zlib dependency.
