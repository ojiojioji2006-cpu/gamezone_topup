/* ==========================================================================
   GAMEZONE TOPUP — Admin Panel Scripts (Charts & Modals)
   ========================================================================== */

(function () {
    "use strict";

    document.addEventListener("DOMContentLoaded", function () {
        // 1. Grafik Transaksi Harian & Bulanan (Native Canvas 2D — Acid Lime x Emerald)
        const canvas = document.getElementById("adminTxChart");
        const chartDataScript = document.getElementById("adminChartData");
        const revenueSummaryEl = document.getElementById("chartRevenueSummary");

        if (canvas && chartDataScript) {
            let chartDataset = null;
            try {
                chartDataset = JSON.parse(chartDataScript.textContent);
            } catch (e) {
                chartDataset = null;
            }

            let activeMode = "daily";

            function drawLineChart(mode) {
                if (!chartDataset || !chartDataset[mode]) return;
                const data = chartDataset[mode];
                const labels = data.labels || [];
                const counts = data.counts || [];
                const revenues = data.revenues || [];

                const totalRev = revenues.reduce((acc, v) => acc + Number(v || 0), 0);
                if (revenueSummaryEl) {
                    const labelText = mode === "daily" ? "7 Hari Terakhir" : "6 Bulan Terakhir";
                    const formattedRev = typeof window.formatRupiah === "function"
                        ? window.formatRupiah(totalRev)
                        : "Rp " + totalRev.toLocaleString("id-ID");
                    revenueSummaryEl.textContent = "Omzet (" + labelText + "): " + formattedRev;
                }

                const dpr = window.devicePixelRatio || 1;
                const rect = canvas.parentElement.getBoundingClientRect();
                const width = Math.max(260, rect.width);
                const height = 235;

                canvas.width = width * dpr;
                canvas.height = height * dpr;
                canvas.style.width = width + "px";
                canvas.style.height = height + "px";

                const ctx = canvas.getContext("2d");
                ctx.scale(dpr, dpr);
                ctx.clearRect(0, 0, width, height);

                const padTop = 24;
                const padRight = 18;
                const padBottom = 32;
                const padLeft = 32;
                const chartW = width - padLeft - padRight;
                const chartH = height - padTop - padBottom;

                const maxVal = Math.max(4, ...counts);
                const steps = 4;

                ctx.font = "500 11px Inter, sans-serif";
                ctx.textAlign = "right";
                ctx.textBaseline = "middle";

                for (let i = 0; i <= steps; i++) {
                    const val = Math.round((maxVal / steps) * (steps - i));
                    const y = Math.round(padTop + (chartH / steps) * i) + 0.5;

                    ctx.strokeStyle = "rgba(255, 255, 255, 0.05)";
                    ctx.lineWidth = 1;
                    ctx.beginPath();
                    ctx.moveTo(padLeft, y);
                    ctx.lineTo(width - padRight, y);
                    ctx.stroke();

                    ctx.fillStyle = "#6b7280";
                    ctx.fillText(String(val), padLeft - 8, y);
                }

                if (labels.length === 0) return;

                const points = counts.map((val, idx) => {
                    const x =
                        labels.length === 1
                            ? padLeft + chartW / 2
                            : padLeft + (chartW / (labels.length - 1)) * idx;
                    const y = padTop + chartH - (val / maxVal) * chartH;
                    return { x, y, val, label: labels[idx] };
                });

                // Area gradient emerald-lime seperti grafik referensi
                const areaGrad = ctx.createLinearGradient(0, padTop, 0, padTop + chartH);
                areaGrad.addColorStop(0, "rgba(185, 248, 91, 0.28)");
                areaGrad.addColorStop(0.55, "rgba(34, 197, 94, 0.14)");
                areaGrad.addColorStop(1, "rgba(34, 197, 94, 0.0)");

                ctx.beginPath();
                ctx.moveTo(points[0].x, padTop + chartH);
                points.forEach((p) => ctx.lineTo(p.x, p.y));
                ctx.lineTo(points[points.length - 1].x, padTop + chartH);
                ctx.closePath();
                ctx.fillStyle = areaGrad;
                ctx.fill();

                // Garis utama lime-emerald tajam
                const lineGrad = ctx.createLinearGradient(padLeft, 0, width - padRight, 0);
                lineGrad.addColorStop(0, "#22c55e");
                lineGrad.addColorStop(1, "#b9f85b");

                ctx.beginPath();
                points.forEach((p, idx) => {
                    if (idx === 0) ctx.moveTo(p.x, p.y);
                    else ctx.lineTo(p.x, p.y);
                });
                ctx.strokeStyle = lineGrad;
                ctx.lineWidth = 2.2;
                ctx.lineJoin = "round";
                ctx.lineCap = "round";
                ctx.stroke();

                ctx.textAlign = "center";
                points.forEach((p) => {
                    ctx.beginPath();
                    ctx.arc(p.x, p.y, 3.8, 0, Math.PI * 2);
                    ctx.fillStyle = "#15171b";
                    ctx.fill();
                    ctx.lineWidth = 2;
                    ctx.strokeStyle = "#b9f85b";
                    ctx.stroke();

                    ctx.fillStyle = "#e5e7eb";
                    ctx.font = "600 11px Inter, sans-serif";
                    ctx.fillText(String(p.val), p.x, p.y - 12);

                    ctx.fillStyle = "#6b7280";
                    ctx.font = "500 11px Inter, sans-serif";
                    ctx.fillText(p.label, p.x, height - 10);
                });
            }

            document.querySelectorAll(".chart-tab-btn").forEach(function (btn) {
                btn.addEventListener("click", function () {
                    activeMode = btn.getAttribute("data-chart-mode") || "daily";
                    document.querySelectorAll(".chart-tab-btn").forEach(function (b) {
                        b.classList.remove("active");
                    });
                    btn.classList.add("active");
                    drawLineChart(activeMode);
                });
            });

            drawLineChart(activeMode);
            window.addEventListener("resize", function () {
                drawLineChart(activeMode);
            });
        }

        // 2. Modal Update Status Pesanan (Kelola Pesanan)
        const txModal = document.getElementById("txUpdateModal");
        const txForm = document.getElementById("txUpdateForm");
        document.querySelectorAll(".js-open-tx-modal").forEach(function (btn) {
            btn.addEventListener("click", function () {
                if (!txModal || !txForm) return;
                txForm.action = btn.getAttribute("data-action");
                document.getElementById("txModalInvoice").textContent = btn.getAttribute("data-invoice");
                document.getElementById("txModalGame").textContent = btn.getAttribute("data-game");
                document.getElementById("txModalUserId").textContent = btn.getAttribute("data-userid");
                document.getElementById("txModalTotal").textContent = btn.getAttribute("data-total");
                document.getElementById("txModalPayerNote").textContent = btn.getAttribute("data-payer-note");
                document.getElementById("txModalPaymentStatus").value = btn.getAttribute("data-payment-status");
                document.getElementById("txModalDeliveryStatus").value = btn.getAttribute("data-delivery-status");
                document.getElementById("txModalAdminNote").value = btn.getAttribute("data-admin-note") || "";

                txModal.classList.add("open");
                txModal.setAttribute("aria-hidden", "false");
            });
        });

        // 3. Modal Edit Pengguna (Kelola Pengguna)
        const userModal = document.getElementById("userEditModal");
        const userForm = document.getElementById("userEditForm");
        document.querySelectorAll(".js-open-user-modal").forEach(function (btn) {
            btn.addEventListener("click", function () {
                if (!userModal || !userForm) return;
                userForm.action = btn.getAttribute("data-action");
                document.getElementById("userModalUsername").textContent = "@" + btn.getAttribute("data-username");
                document.getElementById("userModalFullName").value = btn.getAttribute("data-fullname") || "";
                document.getElementById("userModalWhatsapp").value = btn.getAttribute("data-whatsapp") || "";
                document.getElementById("userModalRole").value = btn.getAttribute("data-role") || "user";

                userModal.classList.add("open");
                userModal.setAttribute("aria-hidden", "false");
            });
        });

        // 4. Mode Edit / Tambah Voucher (Kelola Voucher)
        const voucherForm = document.getElementById("voucherAdminForm");
        const voucherHeading = document.getElementById("voucherFormHeading");
        const voucherResetBtn = document.getElementById("resetVoucherFormBtn");
        const voucherSubmitBtn = document.getElementById("voucherSubmitBtn");

        if (voucherForm) {
            const vStart = document.getElementById("v_start");
            const vEnd = document.getElementById("v_end");

            function setDefaultVoucherDates() {
                const today = new Date();
                const nextMonth = new Date();
                nextMonth.setDate(today.getDate() + 30);
                if (vStart && !vStart.value) vStart.value = today.toISOString().slice(0, 10);
                if (vEnd && !vEnd.value) vEnd.value = nextMonth.toISOString().slice(0, 10);
            }
            setDefaultVoucherDates();

            document.querySelectorAll(".js-edit-voucher").forEach(function (btn) {
                btn.addEventListener("click", function () {
                    document.getElementById("v_id").value = btn.getAttribute("data-id") || "";
                    document.getElementById("v_code").value = btn.getAttribute("data-code") || "";
                    document.getElementById("v_title").value = btn.getAttribute("data-title") || "";
                    document.getElementById("v_desc").value = btn.getAttribute("data-desc") || "";
                    document.getElementById("v_type").value = btn.getAttribute("data-type") || "percent";
                    document.getElementById("v_value").value = btn.getAttribute("data-value") || "";
                    document.getElementById("v_min").value = btn.getAttribute("data-min") || "0";
                    document.getElementById("v_max").value = btn.getAttribute("data-max") || "";
                    document.getElementById("v_limit").value = btn.getAttribute("data-limit") || "";
                    document.getElementById("v_start").value = btn.getAttribute("data-start") || "";
                    document.getElementById("v_end").value = btn.getAttribute("data-end") || "";
                    document.getElementById("v_active").checked = btn.getAttribute("data-active") === "1";

                    if (voucherHeading) voucherHeading.textContent = "Edit Voucher: " + btn.getAttribute("data-code");
                    if (voucherSubmitBtn) voucherSubmitBtn.textContent = "Simpan Perubahan Voucher";
                    if (voucherResetBtn) voucherResetBtn.style.display = "inline-flex";
                    voucherForm.scrollIntoView({ behavior: "smooth", block: "start" });
                });
            });

            if (voucherResetBtn) {
                voucherResetBtn.addEventListener("click", function () {
                    voucherForm.reset();
                    document.getElementById("v_id").value = "";
                    document.getElementById("v_active").checked = true;
                    setDefaultVoucherDates();
                    if (voucherHeading) voucherHeading.textContent = "Tambah Voucher Baru";
                    if (voucherSubmitBtn) voucherSubmitBtn.textContent = "Simpan Voucher";
                    voucherResetBtn.style.display = "none";
                });
            }
        }
    });
})();