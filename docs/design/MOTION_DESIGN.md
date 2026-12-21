# Motion design

The shared easing curve is cubic-bezier(.21,.75,.28,1). Use 165 ms for direct feedback, 350 ms for changes of surface, 600 ms for comparison bars and 720–800 ms for introductory movement. Dialogs use a native modal backdrop and a short entrance. Only real pending HTTP work drives the loading spinner.

Four beveled planes use a procedural shader for specular bands, rims and translucent faces. The camera is orthographic. A small sinusoidal displacement and pointer offset keep the stack legible. The five selectable stages are an illustration. Changing stages changes a rim highlight, without dispatching a tool. Off-screen and hidden pages stop the render loop. A resize observer adjusts resolution. Unmount cancels callbacks and disposes geometry, materials, texture and renderer following the [Three.js cleanup guide](https://threejs.org/manual/pages/cleanup.html).

The architecture diagram shows allowed transitions. Recorded playback advances one recorded entry every 1.05 seconds. Repeated tool entries can share the same graph node. Playback timing is illustrative. The run's measured latency is displayed separately. Reduced motion disables decorative CSS animation, smooth scrolling, drift and pointer parallax. Manual trace navigation remains available.
