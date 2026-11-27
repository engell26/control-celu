// Pruebas de validarLayout y crearPulsador: node prueba_logica.js
const fs = require("fs"), assert = require("assert");
const html = fs.readFileSync(__dirname + "/static/index.html", "utf8");
const m = html.match(/\/\/ INICIO logicaPura([\s\S]*?)\/\/ FIN logicaPura/);
const { IDS, validarLayout, crearPulsador } = new Function(m[1] + "; return { IDS, validarLayout, crearPulsador };")();

// ---- validarLayout ----
const bueno = { cx: 0.5, cy: 0.25, escala: 1.5, oculto: true };
let r = validarLayout({ A: bueno, noexiste: bueno });
assert.deepStrictEqual(r, { A: bueno });
assert.deepStrictEqual(validarLayout(null), {});
assert.deepStrictEqual(validarLayout([1, 2]), {});
assert.deepStrictEqual(validarLayout("x"), {});
for (const malo of [
  { ...bueno, cx: -0.1 }, { ...bueno, cx: 1.1 }, { ...bueno, cy: NaN }, { ...bueno, cy: Infinity },
  { ...bueno, escala: 0.4 }, { ...bueno, escala: 2.6 }, { ...bueno, escala: "1" }, { cx: 0.5 }, null, 5,
]) assert.deepStrictEqual(validarLayout({ B: malo }), {}, JSON.stringify(malo));
assert.strictEqual(validarLayout({ B: { ...bueno, oculto: "si" } }).B.oculto, false);
assert.strictEqual(validarLayout({ fila2: bueno }).fila2.oculto, false);   // la fila 2 nunca se oculta
assert.deepStrictEqual(validarLayout({ A: { cx: 0, cy: 1, escala: 0.5 }, X: { cx: 1, cy: 0, escala: 2.5 } }).X,
  { cx: 1, cy: 0, escala: 2.5, oculto: false });                            // limites incluidos
assert.deepStrictEqual(validarLayout({ __proto__: bueno, constructor: bueno }), {});
assert(IDS.includes("fila2") && IDS.length === 17);

// ---- crearPulsador (duracion minima 70 ms) ----
function entorno() {
  const e = { t: 0, timers: [], log: [], nextId: 1 };
  e.dep = {
    now: () => e.t,
    setTimeout: (f, ms) => { const id = e.nextId++; e.timers.push({ id, f, en: e.t + ms }); return id; },
    clearTimeout: (id) => { e.timers = e.timers.filter(x => x.id !== id); },
    aplicar: (n, a) => e.log.push(n + (a ? "+" : "-") + "@" + e.t),
  };
  e.avanzar = (ms) => {
    const fin = e.t + ms;
    for (;;) {
      const sig = e.timers.filter(x => x.en <= fin).sort((a, b) => a.en - b.en)[0];
      if (!sig) break;
      e.t = sig.en; e.timers = e.timers.filter(x => x !== sig); sig.f();
    }
    e.t = fin;
  };
  return e;
}
let e = entorno(), p = crearPulsador(70, e.dep);
p.poner("A", true);  assert.deepStrictEqual(e.log, ["A+@0"]);            // presion inmediata
e.avanzar(10); p.poner("A", false);                                      // toque corto: se difiere
assert.deepStrictEqual(e.log, ["A+@0"]);
e.avanzar(59); assert.deepStrictEqual(e.log, ["A+@0"]);
e.avanzar(1);  assert.deepStrictEqual(e.log, ["A+@0", "A-@70"]);         // suelta a los 70 ms
// toque largo: suelta inmediata
e = entorno(); p = crearPulsador(70, e.dep);
p.poner("B", true); e.avanzar(100); p.poner("B", false);
assert.deepStrictEqual(e.log, ["B+@0", "B-@100"]);
// re-presionar durante la espera cancela la liberacion
e = entorno(); p = crearPulsador(70, e.dep);
p.poner("X", true); e.avanzar(10); p.poner("X", false); e.avanzar(20); p.poner("X", true);
e.avanzar(200);
assert.deepStrictEqual(e.log, ["X+@0"]);
p.poner("X", false);                                                      // ahora si, >70 ms desde la re-presion
assert.deepStrictEqual(e.log, ["X+@0", "X-@230"]);
// soltar sin haber presionado, y presion repetida, no hacen nada raro
e = entorno(); p = crearPulsador(70, e.dep);
p.poner("Y", false); p.poner("Y", true); p.poner("Y", true);
assert.deepStrictEqual(e.log, ["Y+@0"]);
// botones independientes y limpiar()
p.poner("LT", true); e.avanzar(5); p.poner("LT", false); p.limpiar(); e.avanzar(500);
assert.deepStrictEqual(e.log, ["Y+@0", "LT+@0"]);
console.log("validarLayout y crearPulsador: todas las pruebas OK");
