import { useEffect, useRef } from "react";
import * as T from "three";
export default function Core({ stage }: { stage: number }) {
  const host = useRef<HTMLDivElement>(null),
    active = useRef(stage);
  useEffect(() => {
    active.current = stage;
  }, [stage]);
  useEffect(() => {
    const el = host.current!,
      canvas = document.createElement("canvas");
    if (!canvas.getContext("webgl2", { alpha: true, antialias: true })) return;
    const renderer = new T.WebGLRenderer({
      canvas,
      alpha: true,
      antialias: true,
    });
    el.append(canvas);
    const scene = new T.Scene(),
      camera = new T.OrthographicCamera(-4, 4, 4, -4, 0.1, 40);
    camera.position.set(0, 8, 13);
    camera.lookAt(0, 0, 0);
    const group = new T.Group();
    scene.add(group);
    group.rotation.y = -Math.PI / 4;
    const path = new T.Shape(),
      s = 1.88,
      r = 0.34;
    path.moveTo(-s + r, -s);
    path.lineTo(s - r, -s);
    path.quadraticCurveTo(s, -s, s, -s + r);
    path.lineTo(s, s - r);
    path.quadraticCurveTo(s, s, s - r, s);
    path.lineTo(-s + r, s);
    path.quadraticCurveTo(-s, s, -s, s - r);
    path.lineTo(-s, -s + r);
    path.quadraticCurveTo(-s, -s, -s + r, -s);
    const geo = new T.ExtrudeGeometry(path, {
      depth: 0.17,
      bevelThickness: 0.055,
      bevelSize: 0.05,
      bevelSegments: 5,
      curveSegments: innerWidth < 600 ? 6 : 14,
    });
    const layers = [0, 1, 2, 3].map((i) => {
      const mat = new T.ShaderMaterial({
        transparent: true,
        uniforms: { level: { value: i }, pulse: { value: 0 } },
        vertexShader:
          "varying vec3 pos,N; void main(){pos=position;N=normal;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}",
        fragmentShader: `varying vec3 pos,N;uniform float level,pulse;
 void main(){
 vec2 p=pos.xy;vec2 q=abs(p)-1.54;float d=.39-length(max(q,0.))-min(max(q.x,q.y),0.);
 float a=sin(p.x*2.+p.y*.7);float light=.5+.5*sin(p.x*1.7-p.y*.8+.5);
 float top=smoothstep(.8,1.,N.z);
 float stripe=pow(abs(sin(p.x*2.6+p.y*.5)),24.);
 vec3 mint=vec3(.27,1.,.78);
 vec3 edge=mix(vec3(.004,.21,.18),vec3(.04,.87,.64),light*.75+.17*a)+stripe*.5+pow(abs(sin(32.*pos.z)),12.)*.25;
 vec3 face=mix(vec3(.005,.225,.21),vec3(.015,.8,.55),.45+.22*a+.16*p.y+.12*light);
 if(level==1.||level==3.){face=mix(mint,vec3(.93,1.,1.),light*.74+.25);edge=mix(edge,vec3(.82,1.,.95),.48);}
 float rim=exp(-abs(d-.078)*85.)+.5*exp(-abs(d-.14)*110.);
 vec3 col=mix(edge,face,top)+rim*.66+pow(max(0.,1.-abs(N.z-.55)*2.),3.)*.76;
 col+=mint*exp(-d*6.)*(.36+pulse*.52);
 if(level==3.){float dotGrid=step(.96,cos(43.*p.x))*step(.96,cos(43.*p.y));col+=dotGrid*.16;}
 gl_FragColor=vec4(col,level==3.||level==1.?mix(.93,.56,top):.99);
 }`,
      });
      const mesh = new T.Mesh(geo, mat);
      mesh.rotation.x = -Math.PI / 2;
      mesh.renderOrder = i;
      group.add(mesh);
      return mesh;
    });
    const stamp = document.createElement("canvas");
    stamp.width = 480;
    stamp.height = 420;
    const paint = stamp.getContext("2d")!;
    paint.scale(10, 10);
    paint.fillStyle = "#ffffff";
    paint.fill(
      new Path2D(
        "M2 40V10L13 3 24 13 36 3 46 10V40L36 33V17L24 27 13 17V33ZM17 25L24 31 32 25V34L24 40 17 34Z",
      ),
    );
    const tex = new T.CanvasTexture(stamp);
    const logo = new T.Mesh(
      new T.PlaneGeometry(1.76, 1.54),
      new T.MeshBasicMaterial({
        map: tex,
        transparent: true,
        depthTest: false,
      }),
    );
    logo.renderOrder = 5;
    logo.rotation.x = -Math.PI / 2;
    group.add(logo);
    let targetX = 0,
      targetY = 0,
      visible = false,
      frame = 0,
      x = 0,
      y = 0,
      last = 0,
      disposed = false;
    const reduced = matchMedia("(prefers-reduced-motion: reduce)");
    function draw(now: number) {
      if (disposed) return;
      const t = reduced.matches ? 0 : now * 0.001;
      x += (targetX - x) * 0.09;
      y += (targetY - y) * 0.09;
      group.rotation.y = -Math.PI / 4 + x * 0.14;
      group.rotation.x = y * 0.08;
      layers.forEach((m, i) => {
        m.position.y =
          [-1.22, -0.62, 0.12, 1.08][i] + Math.sin(t * 1.25 + i * 0.56) * 0.065;
        m.material.uniforms.pulse.value = active.current % 4 === i ? 1 : 0.1;
      });
      logo.rotation.z = Math.PI / 4;
      logo.position.y = layers[3].position.y + 0.231;
      renderer.render(scene, camera);
    }
    function tick(now: number) {
      if (!visible || document.hidden) return;
      if (now - last > (innerWidth < 640 ? 30 : 15)) {
        draw(now);
        last = now;
      }
      if (!reduced.matches) frame = requestAnimationFrame(tick);
    }
    function start() {
      cancelAnimationFrame(frame);
      last = -100;
      tick(performance.now());
    }
    const io = new IntersectionObserver(([e]) => {
      visible = e.isIntersecting;
      start();
    });
    io.observe(el);
    const ro = new ResizeObserver(() => {
      renderer.setPixelRatio(
        Math.min(devicePixelRatio, innerWidth < 600 ? 1.25 : 2),
      );
      renderer.setSize(el.clientWidth, el.clientWidth);
      start();
    });
    ro.observe(el);
    const move = (e: PointerEvent) => {
      if (!reduced.matches) {
        targetX = e.offsetX / el.clientWidth - 0.5;
        targetY = e.offsetY / el.clientWidth - 0.5;
      }
    };
    canvas.onpointermove = move;
    canvas.onpointerleave = () => {
      targetX = targetY = 0;
    };
    document.addEventListener("visibilitychange", start);
    reduced.addEventListener("change", start);
    return () => {
      disposed = true;
      io.disconnect();
      ro.disconnect();
      cancelAnimationFrame(frame);
      document.removeEventListener("visibilitychange", start);
      reduced.removeEventListener("change", start);
      geo.dispose();
      layers.forEach((m) => m.material.dispose());
      tex.dispose();
      logo.geometry.dispose();
      logo.material.dispose();
      renderer.dispose();
      canvas.remove();
    };
  }, []);
  return (
    <div className="core" ref={host}>
      <div className="fallback">
        <img src="/mark.svg" alt="" />
      </div>
    </div>
  );
}
