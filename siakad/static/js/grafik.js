/* SIAKAD Sains Data - line chart ringan tanpa library.
   Pakai di template:
     {{ konfigurasi|json_script:"grafik-1" }}
     <div class="garis" data-grafik="grafik-1" role="img" aria-label="..."></div>
   Konfigurasi (disusun di apps/core/analitik.py):
     x[], min, max, ticks[], satuan ("%" atau ""), desimal, seri[{nama, data[]}],
     ambang & ambangLabel (opsional), tip[] dan catatan[] (opsional, teks tooltip per titik).
   Gaya grafik tren (opsional, dipakai grafik IPK): pita [[dari, sampai], ...] = latar berpita,
     gridX = garis vertikal per titik, nilaiTitik = angka di atas titik,
     tren {arah NAIK|TURUN|STABIL, warna, i0, i1, v0, v1} = panah tren regresi + lencana TREN NAIK/TURUN.
   gaya "polos" (grafik IPS): panel abu-abu, kisi putih (utama + minor), titik kecil; seri.warnaBawah =
     warna titik yang nilainya di bawah ambang.
   Digambar pada ukuran piksel asli dan digambar ulang saat lebar berubah (ResizeObserver).
*/
(function () {
  "use strict";
  var WARNA = ["#1aa898", "#b8870a"];  // tervalidasi beda untuk buta warna; kontras rendah ditolong label + tabel
  var NS = "http://www.w3.org/2000/svg";

  function el(nama, attr) {
    var e = document.createElementNS(NS, nama);
    Object.keys(attr || {}).forEach(function (k) { e.setAttribute(k, attr[k]); });
    return e;
  }
  function teks(nama, attr, isi) { var e = el(nama, attr); e.textContent = isi; return e; }

  function gambar(wadah) {
    var sumber = document.getElementById(wadah.dataset.grafik);
    if (!sumber) return;
    var c = JSON.parse(sumber.textContent);
    var W = wadah.clientWidth, H = wadah.clientHeight;
    if (!W) return;
    var fmt = function (v) {
      return v == null ? "–" : Number(v).toLocaleString("id-ID", { minimumFractionDigits: c.desimal, maximumFractionDigits: c.desimal }) + (c.satuan || "");
    };
    var polos = c.gaya === "polos";
    var sempit = W < 520, kiri = 44, kanan = polos ? 24 : (c.seri.length <= 4 && !sempit ? 72 : 16), atas = 16, bawah = 28;
    var n = c.x.length;
    var lx = function (i) { return kiri + (n === 1 ? (W - kiri - kanan) / 2 : i * (W - kiri - kanan) / (n - 1)); };
    var ly = function (v) { return atas + (1 - (v - c.min) / (c.max - c.min)) * (H - atas - bawah); };

    var svg = el("svg", { viewBox: "0 0 " + W + " " + H, "aria-hidden": "true" });
    if (polos) {
      svg.appendChild(el("rect", { "class": "g-panel", x: kiri, y: atas, width: W - kiri - kanan, height: H - atas - bawah }));
      for (var m = 0; m < c.ticks.length - 1; m++) {
        var tengah = (c.ticks[m] + c.ticks[m + 1]) / 2;
        svg.appendChild(el("line", { "class": "g-kisi-minor", x1: kiri, x2: W - kanan, y1: ly(tengah), y2: ly(tengah) }));
      }
      c.x.forEach(function (x, i) {
        svg.appendChild(el("line", { "class": "g-kisi", x1: lx(i), x2: lx(i), y1: atas, y2: H - bawah }));
      });
    }
    (c.pita || []).forEach(function (p) {
      svg.appendChild(el("rect", { "class": "g-pita", x: kiri, width: W - kiri - kanan,
        y: ly(p[1]), height: ly(p[0]) - ly(p[1]) }));
    });
    if (c.gridX) {
      c.x.forEach(function (x, i) {
        svg.appendChild(el("line", { "class": "g-grid-x", x1: lx(i), x2: lx(i), y1: atas, y2: H - bawah }));
      });
    }
    c.ticks.forEach(function (t) {
      svg.appendChild(el("line", { "class": polos ? "g-kisi" : "g-grid", x1: kiri, x2: W - kanan, y1: ly(t), y2: ly(t) }));
      var tl = (t % 1 || polos) ? t.toLocaleString("id-ID", { minimumFractionDigits: 1 }) : String(t);
      svg.appendChild(teks("text", { "class": "g-sumbu", x: kiri - 8, y: ly(t) + 4, "text-anchor": "end" }, tl + (c.satuan || "")));
    });
    var langkah = sempit ? Math.ceil(n / 6) : 1;
    c.x.forEach(function (x, i) {
      if (i % langkah === 0 || i === n - 1) svg.appendChild(teks("text", { "class": "g-sumbu", x: lx(i), y: H - 6, "text-anchor": "middle" }, x));
    });
    if (c.ambang != null) {
      svg.appendChild(el("line", { "class": "g-ambang", x1: kiri, x2: W - kanan, y1: ly(c.ambang), y2: ly(c.ambang) }));
      // Label batas pindah ke kiri bila lencana tren turun menempati pojok kanan atas.
      var labelKiri = c.tren && c.tren.arah !== "NAIK";
      svg.appendChild(teks("text", { "class": "g-ambang-teks", x: labelKiri ? kiri + 6 : W - kanan, y: ly(c.ambang) - 6,
        "text-anchor": labelKiri ? "start" : "end" }, c.ambangLabel || ""));
    }
    if (c.tren && c.tren.arah !== "STABIL") panahTren(svg, c.tren, lx, ly, sempit);
    c.seri.forEach(function (s, k) {
      var warna = s.warna || WARNA[k % WARNA.length], d = "", akhir = null;
      s.data.forEach(function (v, i) {
        if (v == null) return;
        d += (d ? "L" : "M") + lx(i).toFixed(1) + " " + ly(v).toFixed(1);
        akhir = [lx(i), ly(v)];
      });
      svg.appendChild(el("path", { "class": "g-seri", d: d, stroke: warna }));
      s.data.forEach(function (v, i) {
        if (v == null) return;
        var bawahAmbang = s.warnaBawah && c.ambang != null && v < c.ambang;
        svg.appendChild(el("circle", { "class": "g-titik", cx: lx(i), cy: ly(v), r: polos ? 4 : (c.nilaiTitik ? 6 : 4.5),
          fill: bawahAmbang ? s.warnaBawah : warna }));
        if (c.nilaiTitik && (!sempit || i === n - 1 || i === 0)) {
          svg.appendChild(teks("text", { "class": "g-nilai", x: lx(i), y: ly(v) - 12, "text-anchor": "middle", fill: warna }, fmt(v)));
        }
      });
      if (akhir && kanan > 20) svg.appendChild(teks("text", { "class": "g-label", x: akhir[0] + 10, y: akhir[1] + 4, fill: warna }, s.nama));
    });
    if (c.tren) {
      var titikData = [];
      c.seri[0].data.forEach(function (v, i) { if (v != null) titikData.push([lx(i), ly(v)]); });
      lencanaTren(svg, c.tren, titikData, kiri, W - kanan, atas, H - bawah, sempit);
    }
    var silang = el("line", { "class": "g-silang", x1: 0, x2: 0, y1: atas, y2: H - bawah });
    svg.appendChild(silang);
    var aktif = c.seri.map(function (s, k) {
      var t = el("circle", { "class": "g-aktif", r: 7, fill: s.warna || WARNA[k % WARNA.length], stroke: "#fff", "stroke-width": 2.5 });
      svg.appendChild(t);
      return t;
    });

    var tip = document.createElement("div");
    tip.className = "g-tip";
    wadah.replaceChildren(svg, tip);

    function tunjuk(px) {
      var i = Math.max(0, Math.min(n - 1, Math.round((px - kiri) / ((W - kiri - kanan) / Math.max(1, n - 1)))));
      silang.setAttribute("x1", lx(i)); silang.setAttribute("x2", lx(i));
      c.seri.forEach(function (s, k) {
        var v = s.data[i];
        aktif[k].setAttribute("cx", lx(i)); aktif[k].setAttribute("cy", v == null ? -99 : ly(v));
      });
      tip.replaceChildren();
      var judul = document.createElement("b");
      judul.textContent = (c.tip && c.tip[i]) || c.x[i];
      tip.appendChild(judul);
      c.seri.forEach(function (s, k) {
        tip.appendChild(document.createElement("br"));
        var titik = document.createElement("i");
        titik.style.background = s.warna || WARNA[k % WARNA.length];
        var nilai = document.createElement("b");
        nilai.textContent = fmt(s.data[i]);
        tip.append(titik, s.nama + ": ", nilai);
      });
      if (c.catatan && c.catatan[i]) { tip.appendChild(document.createElement("br")); tip.append(c.catatan[i]); }
      var x = lx(i) + 12;
      if (x + tip.offsetWidth > W) x = lx(i) - tip.offsetWidth - 12;
      tip.style.left = Math.max(0, x) + "px";
      wadah.classList.add("hover");
    }
    svg.addEventListener("pointermove", function (e) { tunjuk(e.clientX - svg.getBoundingClientRect().left); });
    svg.addEventListener("pointerleave", function () { wadah.classList.remove("hover"); });
  }

  /* Panah tren: kurva Bezier dari awal ke akhir garis regresi, makin lebar ke arah kepala panah
     (meniru gaya "trend naik / trend turun"). Hanya hiasan: arah tren juga ditulis di lencana dan tabel. */
  function panahTren(svg, t, lx, ly, sempit) {
    var x0 = lx(t.i0), y0 = ly(t.v0), x1 = lx(t.i1), y1 = ly(t.v1);
    var dx = x1 - x0, dy = y1 - y0, pj = Math.sqrt(dx * dx + dy * dy) || 1;
    var nx = -dy / pj, ny = dx / pj;                       // normal kiri
    var lengkung = (t.arah === "NAIK" ? 1 : -1) * 0.14 * pj; // naik melengkung ke bawah, turun ke atas
    var cx = (x0 + x1) / 2 + nx * lengkung, cy = (y0 + y1) / 2 + ny * lengkung;
    function b(u) {
      var a = 1 - u;
      return [a * a * x0 + 2 * a * u * cx + u * u * x1, a * a * y0 + 2 * a * u * cy + u * u * y1];
    }
    function turunan(u) {
      var tx = 2 * (1 - u) * (cx - x0) + 2 * u * (x1 - cx), ty = 2 * (1 - u) * (cy - y0) + 2 * u * (y1 - cy);
      var p = Math.sqrt(tx * tx + ty * ty) || 1;
      return [tx / p, ty / p];
    }
    var lebar = sempit ? 9 : 14, batas = 0.82, kiri = [], kanan = [];
    for (var k = 0; k <= 24; k++) {
      var u = batas * k / 24, p = b(u), d = turunan(u), w = 1 + lebar * u / batas;
      kiri.push((p[0] - d[1] * w).toFixed(1) + "," + (p[1] + d[0] * w).toFixed(1));
      kanan.unshift((p[0] + d[1] * w).toFixed(1) + "," + (p[1] - d[0] * w).toFixed(1));
    }
    var dasar = b(batas), arah = turunan(batas), kepala = lebar * 2.1;
    var ujung = [x1 + arah[0] * 6, y1 + arah[1] * 6];
    var titik = kiri.concat([
      (dasar[0] - arah[1] * kepala).toFixed(1) + "," + (dasar[1] + arah[0] * kepala).toFixed(1),
      ujung[0].toFixed(1) + "," + ujung[1].toFixed(1),
      (dasar[0] + arah[1] * kepala).toFixed(1) + "," + (dasar[1] - arah[0] * kepala).toFixed(1)
    ], kanan);
    svg.appendChild(el("polygon", { "class": "g-panah", points: titik.join(" "), fill: t.warna }));
  }

  // Lencana di pojok yang paling jauh dari titik data dan garisnya, agar tidak menutupi data.
  function lencanaTren(svg, t, titik, kiri, kanan, atas, bawah, sempit) {
    var r = sempit ? 27 : 36;
    var sampel = titik.slice();
    for (var i = 1; i < titik.length; i++) sampel.push([(titik[i - 1][0] + titik[i][0]) / 2, (titik[i - 1][1] + titik[i][1]) / 2]);
    var calon = [[kiri + r + 10, atas + r + 6], [kanan - r - 10, atas + r + 6], [kiri + r + 10, bawah - r - 6], [kanan - r - 10, bawah - r - 6]];
    var terbaik = calon[0], jarak = -1;
    calon.forEach(function (c) {
      var m = Infinity;
      sampel.forEach(function (p) { m = Math.min(m, (c[0] - p[0]) * (c[0] - p[0]) + (c[1] - p[1]) * (c[1] - p[1])); });
      if (m > jarak) { jarak = m; terbaik = c; }
    });
    var x = terbaik[0], y = terbaik[1];
    var g = el("g", { "class": "g-lencana" });
    g.appendChild(el("circle", { cx: x, cy: y, r: r, fill: t.warna }));
    g.appendChild(teks("text", { x: x, y: y - (sempit ? 2 : 3), "text-anchor": "middle" }, "TREN"));
    g.appendChild(teks("text", { x: x, y: y + (sempit ? 11 : 14), "text-anchor": "middle" }, t.arah));
    svg.appendChild(g);
  }

  var pengamat = typeof ResizeObserver === "function"
    ? new ResizeObserver(function (es) { es.forEach(function (e) { gambar(e.target); }); })
    : null;

  // Dipanggil juga oleh halaman yang menampilkan grafik di dalam dialog (Perwalian).
  window.pasangGrafik = function (akar) {
    (akar || document).querySelectorAll(".garis[data-grafik]").forEach(function (w) {
      gambar(w);
      if (pengamat) pengamat.observe(w);
    });
  };
  window.pasangGrafik(document);
})();
