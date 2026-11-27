// Prueba de giroAStick: node prueba_giro.js (extrae la funcion de static/index.html)
const fs = require("fs"), assert = require("assert");
const html = fs.readFileSync(__dirname + "/static/index.html", "utf8");
const m = html.match(/\/\/ INICIO giroAStick([\s\S]*?)\/\/ FIN giroAStick/);
const giroAStick = new Function(m[1] + "; return giroAStick;")();
const A = { sens: 1, anti: 0.15, invH: false, invV: false };
const cerca = (a, b) => assert(Math.abs(a - b) < 1e-9, a + " != " + b);
let r;
r = giroAStick(0.5, 0.2, 90, A);    cerca(r.rx, -(0.15 + 0.85 * 0.5)); cerca(r.ry, -(0.15 + 0.85 * 0.2));
r = giroAStick(0.5, 0.2, 270, A);   cerca(r.rx, 0.575); cerca(r.ry, 0.32);
r = giroAStick(0.5, 0.2, -90, A);   cerca(r.rx, 0.575);
r = giroAStick(0.5, 0.2, 0, A);     assert.deepStrictEqual(r, { rx: 0, ry: 0 });
r = giroAStick(0.5, 0.2, 180, A);   assert.deepStrictEqual(r, { rx: 0, ry: 0 });
r = giroAStick(0.02, -0.029, 270, A); assert.deepStrictEqual(r, { rx: 0, ry: 0 }); // zona muerta
r = giroAStick(0.031, 0, 270, A);   cerca(r.rx, 0.15 + 0.85 * 0.031);               // antizona muerta
r = giroAStick(5, -5, 270, A);      cerca(r.rx, 1); cerca(r.ry, -1);                // clamp
r = giroAStick(0.5, 0.2, 270, { ...A, invH: true, invV: true }); cerca(r.rx, -0.575); cerca(r.ry, -0.32);
r = giroAStick(0.5, 0, 270, { ...A, sens: 2 }); cerca(r.rx, 1);                     // sensibilidad
r = giroAStick(NaN, 0, 270, A);     assert.strictEqual(r.rx, 0);
console.log("giroAStick: todas las pruebas OK");
