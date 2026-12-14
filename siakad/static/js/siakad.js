/* SIAKAD Sains Data - perilaku kecil bersama di semua halaman (tanpa library).
   1. Toast pesan: tutup manual, hilang otomatis (jeda saat kursor di atasnya).
   2. Dialog konfirmasi: <form data-konfirmasi="..."> memakai dialog beranimasi, bukan confirm() bawaan browser.
   3. Tombol lihat/sembunyikan password di setiap isian password.
*/
(function () {
  "use strict";

  /* ---------- 1. toast ---------- */
  function siapkanToast(toast) {
    var sisa = Number(toast.dataset.durasi) || 0;
    var mulai = 0;
    var timer = null;

    function tutup() {
      if (toast.classList.contains("keluar")) return;
      clearTimeout(timer);
      toast.classList.add("keluar");
      // animationend kadang tidak terpicu (mis. tab di latar belakang), jadi ada cadangan setTimeout.
      toast.addEventListener("animationend", function () { toast.remove(); }, { once: true });
      setTimeout(function () { toast.remove(); }, 400);
    }
    function jalan() {
      if (sisa <= 0) return;
      mulai = Date.now();
      timer = setTimeout(tutup, sisa);
    }
    function jeda() {
      if (!timer) return;
      clearTimeout(timer);
      timer = null;
      sisa -= Date.now() - mulai;
    }

    var tombol = toast.querySelector(".toast__tutup");
    if (tombol) tombol.addEventListener("click", tutup);
    toast.addEventListener("mouseenter", jeda);
    toast.addEventListener("mouseleave", jalan);
    toast.addEventListener("focusin", jeda);
    toast.addEventListener("focusout", jalan);
    jalan();
  }
  document.querySelectorAll(".toast").forEach(siapkanToast);

  /* ---------- 2. dialog konfirmasi ---------- */
  var dialog = document.getElementById("dialog-konfirmasi");
  var formMenunggu = null;
  var pengirim = null;

  document.addEventListener("submit", function (e) {
    var form = e.target;
    if (!form.matches("form[data-konfirmasi]")) return;
    if (form.dataset.dikonfirmasi === "1") { form.dataset.dikonfirmasi = ""; return; }
    e.preventDefault();

    // Browser lama tanpa <dialog>: tetap aman memakai confirm bawaan.
    if (!dialog || typeof dialog.showModal !== "function") {
      if (window.confirm(form.dataset.konfirmasi)) { form.dataset.dikonfirmasi = "1"; form.submit(); }
      return;
    }
    formMenunggu = form;
    pengirim = e.submitter || null;
    document.getElementById("dialog-konfirmasi-judul").textContent = form.dataset.konfirmasiJudul || "Yakin?";
    document.getElementById("dialog-konfirmasi-teks").textContent = form.dataset.konfirmasi;
    dialog.querySelector('[data-dialog="ya"]').textContent = form.dataset.konfirmasiTombol || "Ya, lanjutkan";
    dialog.showModal();
    dialog.querySelector('[data-dialog="batal"]').focus();  // tombol aman yang mendapat fokus pertama
  });

  if (dialog) {
    dialog.addEventListener("click", function (e) {
      var aksi = e.target.getAttribute && e.target.getAttribute("data-dialog");
      if (aksi === "batal" || e.target === dialog) {  // klik di luar kotak = batal
        formMenunggu = null;
        dialog.close();
      } else if (aksi === "ya" && formMenunggu) {
        var form = formMenunggu;
        formMenunggu = null;
        dialog.close();
        form.dataset.dikonfirmasi = "1";
        if (form.requestSubmit) form.requestSubmit(pengirim); else form.submit();
      }
    });
  }

  /* ---------- 3. lihat password ---------- */
  var MATA = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>';
  var MATA_TUTUP = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 3l18 18M10.6 10.6a2 2 0 0 0 2.8 2.8M9.4 5.2A9.7 9.7 0 0 1 12 5c6.5 0 10 7 10 7a17 17 0 0 1-3.2 4.2M6.1 6.1C3.6 7.8 2 12 2 12s3.5 7 10 7c1.6 0 3-.4 4.3-1"/></svg>';

  document.querySelectorAll('.field input[type="password"]').forEach(function (input) {
    var bungkus = document.createElement("span");
    bungkus.className = "sandi";
    input.parentNode.insertBefore(bungkus, input);
    bungkus.appendChild(input);

    var tombol = document.createElement("button");
    tombol.type = "button";
    tombol.className = "lihat-sandi";
    tombol.setAttribute("aria-label", "Tampilkan password");
    tombol.setAttribute("aria-pressed", "false");
    tombol.innerHTML = MATA;
    tombol.addEventListener("click", function () {
      var tampil = input.type === "password";
      input.type = tampil ? "text" : "password";
      tombol.innerHTML = tampil ? MATA_TUTUP : MATA;
      tombol.setAttribute("aria-pressed", String(tampil));
      tombol.setAttribute("aria-label", tampil ? "Sembunyikan password" : "Tampilkan password");
      input.focus();
    });
    bungkus.appendChild(tombol);
  });
})();
