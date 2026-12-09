/**
 * AI Human Recognition System - Core Frontend Controller
 * Handles theme switching, responsive sidebar, table filtering, Excel export,
 * employee modals & face image previews, live camera controls, and charts.
 */

(function () {
  "use strict";

  const THEME_STORAGE_KEY = "ahr_ui_theme";
  const SIDEBAR_STORAGE_KEY = "ahr_sidebar_collapsed";

  /* ------------------------------------------------------------------------
     1. Theme Management (Light / Dark Mode)
     ------------------------------------------------------------------------ */
  function getPreferredTheme() {
    const saved = localStorage.getItem(THEME_STORAGE_KEY);
    if (saved === "dark" || saved === "light") return saved;
    return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches
      ? "dark"
      : "light";
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-bs-theme", theme);
    localStorage.setItem(THEME_STORAGE_KEY, theme);
    updateThemeToggleIcons(theme);
    document.dispatchEvent(new CustomEvent("ahr:themechange", { detail: { theme } }));
  }

  function updateThemeToggleIcons(theme) {
    document.querySelectorAll("[data-theme-toggle]").forEach((btn) => {
      const icon = btn.querySelector("i");
      const label = btn.querySelector("[data-theme-label]");
      if (icon) {
        icon.className = theme === "dark" ? "fa-solid fa-sun" : "fa-solid fa-moon";
      }
      if (label) {
        label.textContent = theme === "dark" ? "Light Mode" : "Dark Mode";
      }
      btn.setAttribute(
        "title",
        theme === "dark" ? "Switch to Light Mode" : "Switch to Dark Mode"
      );
    });
  }

  function initThemeToggle() {
    const current = document.documentElement.getAttribute("data-bs-theme") || getPreferredTheme();
    updateThemeToggleIcons(current);

    document.querySelectorAll("[data-theme-toggle]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const active = document.documentElement.getAttribute("data-bs-theme") || "light";
        applyTheme(active === "dark" ? "light" : "dark");
      });
    });
  }

  /* ------------------------------------------------------------------------
     2. Responsive Sidebar & Live Topbar Clock
     ------------------------------------------------------------------------ */
  function initSidebar() {
    const toggleBtn = document.getElementById("sidebarToggleBtn");
    const backdrop = document.getElementById("sidebarBackdrop");
    const isDesktop = () => window.innerWidth >= 992;

    if (isDesktop() && localStorage.getItem(SIDEBAR_STORAGE_KEY) === "true") {
      document.body.classList.add("sidebar-collapsed");
    }

    if (toggleBtn) {
      toggleBtn.addEventListener("click", () => {
        if (isDesktop()) {
          document.body.classList.toggle("sidebar-collapsed");
          localStorage.setItem(
            SIDEBAR_STORAGE_KEY,
            document.body.classList.contains("sidebar-collapsed") ? "true" : "false"
          );
        } else {
          document.body.classList.toggle("sidebar-mobile-open");
        }
      });
    }

    if (backdrop) {
      backdrop.addEventListener("click", () => {
        document.body.classList.remove("sidebar-mobile-open");
      });
    }

    window.addEventListener("resize", () => {
      if (isDesktop()) {
        document.body.classList.remove("sidebar-mobile-open");
      }
    });
  }

  function initLiveClock() {
    const clockEl = document.getElementById("liveSystemClock");
    if (!clockEl) return;
    const tick = () => {
      const now = new Date();
      clockEl.textContent = now.toLocaleString(undefined, {
        weekday: "short",
        month: "short",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      });
    };
    tick();
    setInterval(tick, 1000);
  }

  /* ------------------------------------------------------------------------
     3. Toast Notification Helper
     ------------------------------------------------------------------------ */
  function showToast(message, variant = "primary") {
    const container = document.getElementById("ahrToastContainer");
    if (!container || typeof bootstrap === "undefined") return;

    const iconMap = {
      success: "fa-circle-check",
      danger: "fa-triangle-exclamation",
      warning: "fa-circle-exclamation",
      info: "fa-circle-info",
      primary: "fa-bell",
    };
    const icon = iconMap[variant] || iconMap.primary;

    const toastEl = document.createElement("div");
    toastEl.className = `toast align-items-center text-bg-${variant} border-0 shadow`;
    toastEl.setAttribute("role", "alert");
    toastEl.innerHTML = `
      <div class="d-flex">
        <div class="toast-body d-flex align-items-center gap-2">
          <i class="fa-solid ${icon}"></i>
          <span></span>
        </div>
        <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
      </div>
    `;
    toastEl.querySelector("span").textContent = message;
    container.appendChild(toastEl);

    const toast = new bootstrap.Toast(toastEl, { delay: 3800 });
    toastEl.addEventListener("hidden.bs.toast", () => toastEl.remove());
    toast.show();
  }

  /* ------------------------------------------------------------------------
     4. Login Form Enhancements (Password Toggle + Submit State)
     ------------------------------------------------------------------------ */
  function initLoginPage() {
    const toggleBtn = document.getElementById("togglePasswordBtn");
    const passwordInput = document.getElementById("loginPassword");
    if (toggleBtn && passwordInput) {
      toggleBtn.addEventListener("click", () => {
        const isPassword = passwordInput.type === "password";
        passwordInput.type = isPassword ? "text" : "password";
        const icon = toggleBtn.querySelector("i");
        if (icon) {
          icon.className = isPassword ? "fa-regular fa-eye-slash" : "fa-regular fa-eye";
        }
      });
    }

    const loginForm = document.getElementById("loginForm");
    if (loginForm) {
      loginForm.addEventListener("submit", (e) => {
        if (!loginForm.checkValidity()) {
          e.preventDefault();
          e.stopPropagation();
          loginForm.classList.add("was-validated");
          return;
        }
        const submitBtn = document.getElementById("loginSubmitBtn");
        if (submitBtn) {
          submitBtn.disabled = true;
          submitBtn.innerHTML =
            '<span class="spinner-border spinner-border-sm me-2" role="status"></span>Signing in...';
        }
      });
    }
  }

  /* ------------------------------------------------------------------------
     5. Reusable Table Filtering Controller
     ------------------------------------------------------------------------ */
  function initTableFilters() {
    document.querySelectorAll("[data-filter-table]").forEach((controlsRoot) => {
      const tableSelector = controlsRoot.getAttribute("data-filter-table");
      const table = document.querySelector(tableSelector);
      if (!table) return;

      const tbody = table.querySelector("tbody");
      const countBadge = document.querySelector(
        controlsRoot.getAttribute("data-count-target") || ""
      );

      const applyFilters = () => {
        const rows = Array.from(tbody.querySelectorAll("tr[data-filter-row]"));
        const searchInput = controlsRoot.querySelector("[data-filter-search]");
        const query = (searchInput ? searchInput.value : "").trim().toLowerCase();

        const selects = Array.from(controlsRoot.querySelectorAll("[data-filter-attr]"));
        const dateInput = controlsRoot.querySelector("[data-filter-date]");
        const targetDate = dateInput ? dateInput.value.trim() : "";

        let visibleCount = 0;
        rows.forEach((row) => {
          let matches = true;
          if (query) {
            const haystack = (row.textContent || "").toLowerCase();
            if (!haystack.includes(query)) matches = false;
          }
          if (matches && targetDate) {
            const rowDate = (row.getAttribute("data-date") || "").trim();
            if (rowDate && rowDate !== targetDate) matches = false;
          }
          if (matches) {
            for (const sel of selects) {
              const attr = sel.getAttribute("data-filter-attr");
              const val = (sel.value || "ALL").trim().toUpperCase();
              if (val !== "ALL") {
                const rowVal = (row.getAttribute(`data-${attr}`) || "").trim().toUpperCase();
                if (rowVal !== val) {
                  matches = false;
                  break;
                }
              }
            }
          }
          row.classList.toggle("d-none", !matches);
          if (matches) visibleCount++;
        });

        const emptyRow = tbody.querySelector("tr[data-empty-row]");
        if (emptyRow) {
          emptyRow.classList.toggle("d-none", visibleCount > 0);
        }
        if (countBadge) {
          countBadge.textContent = String(visibleCount);
        }
      };

      controlsRoot.querySelectorAll("input, select").forEach((el) => {
        const evt = el.tagName === "INPUT" && el.type !== "date" ? "input" : "change";
        el.addEventListener(evt, applyFilters);
      });

      const resetBtn = controlsRoot.querySelector("[data-filter-reset]");
      if (resetBtn) {
        resetBtn.addEventListener("click", () => {
          controlsRoot.querySelectorAll("input").forEach((i) => {
            if (i.type !== "hidden") i.value = "";
          });
          controlsRoot.querySelectorAll("select").forEach((s) => {
            s.value = "ALL";
          });
          applyFilters();
        });
      }

      applyFilters();
    });
  }

  /* ------------------------------------------------------------------------
     6. Excel (.xls SpreadsheetML) & CSV Export for Attendance / Reports
     ------------------------------------------------------------------------ */
  function escapeXml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function exportTableToExcel(tableSelector, filenamePrefix) {
    const table = document.querySelector(tableSelector);
    if (!table) return;

    const headers = Array.from(table.querySelectorAll("thead th"))
      .filter((th) => !th.hasAttribute("data-export-ignore"))
      .map((th) => th.textContent.trim());

    const rows = Array.from(table.querySelectorAll("tbody tr[data-filter-row]"))
      .filter((tr) => !tr.classList.contains("d-none"))
      .map((tr) =>
        Array.from(tr.querySelectorAll("td"))
          .filter((td) => !td.hasAttribute("data-export-ignore"))
          .map((td) => td.innerText.replace(/\s+/g, " ").trim())
      );

    if (rows.length === 0) {
      showToast("No visible records to export.", "warning");
      return;
    }

    const xmlRows = [
      `<Row>${headers
        .map((h) => `<Cell ss:StyleID="Header"><Data ss:Type="String">${escapeXml(h)}</Data></Cell>`)
        .join("")}</Row>`,
      ...rows.map(
        (cols) =>
          `<Row>${cols
            .map((val) => `<Cell><Data ss:Type="String">${escapeXml(val)}</Data></Cell>`)
            .join("")}</Row>`
      ),
    ].join("");

    const workbookXml = `<?xml version="1.0" encoding="UTF-8"?>
<?mso-application progid="Excel.Sheet"?>
<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet"
 xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet">
 <Styles>
  <Style ss:ID="Header">
   <Font ss:Bold="1" ss:Color="#FFFFFF"/>
   <Interior ss:Color="#1E3A8A" ss:Pattern="Solid"/>
  </Style>
 </Styles>
 <Worksheet ss:Name="Report">
  <Table>${xmlRows}</Table>
 </Worksheet>
</Workbook>`;

    const blob = new Blob([workbookXml], { type: "application/vnd.ms-excel;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const dateStamp = new Date().toISOString().slice(0, 10);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${filenamePrefix}_${dateStamp}.xls`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    showToast(`Exported ${rows.length} record(s) to Excel.`, "success");
  }

  function exportTableToCsv(tableSelector, filenamePrefix) {
    const table = document.querySelector(tableSelector);
    if (!table) return;

    const headers = Array.from(table.querySelectorAll("thead th"))
      .filter((th) => !th.hasAttribute("data-export-ignore"))
      .map((th) => `"${th.textContent.trim().replace(/"/g, '""')}"`);

    const rows = Array.from(table.querySelectorAll("tbody tr[data-filter-row]"))
      .filter((tr) => !tr.classList.contains("d-none"))
      .map((tr) =>
        Array.from(tr.querySelectorAll("td"))
          .filter((td) => !td.hasAttribute("data-export-ignore"))
          .map((td) => `"${td.innerText.replace(/\s+/g, " ").trim().replace(/"/g, '""')}"`)
          .join(",")
      );

    if (rows.length === 0) {
      showToast("No visible records to export.", "warning");
      return;
    }

    const csv = [headers.join(","), ...rows].join("\r\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const dateStamp = new Date().toISOString().slice(0, 10);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${filenamePrefix}_${dateStamp}.csv`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    showToast(`Exported ${rows.length} record(s) to CSV.`, "success");
  }

  function initExportButtons() {
    document.querySelectorAll("[data-export-excel]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        const serverUrl = btn.getAttribute("data-server-url");
        if (serverUrl && btn.getAttribute("data-prefer-server") === "true") {
          window.location.href = serverUrl;
          return;
        }
        e.preventDefault();
        const tableSel = btn.getAttribute("data-export-excel");
        const prefix = btn.getAttribute("data-filename") || "attendance_report";
        exportTableToExcel(tableSel, prefix);
      });
    });

    document.querySelectorAll("[data-export-csv]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.preventDefault();
        const tableSel = btn.getAttribute("data-export-csv");
        const prefix = btn.getAttribute("data-filename") || "report";
        exportTableToCsv(tableSel, prefix);
      });
    });
  }

  /* ------------------------------------------------------------------------
     7. Employee Management (Edit, Delete, Multi-Image Face Upload Preview)
     ------------------------------------------------------------------------ */
  function initEmployeeManagement() {
    const editModalEl = document.getElementById("editEmployeeModal");
    if (editModalEl) {
      editModalEl.addEventListener("show.bs.modal", (event) => {
        const trigger = event.relatedTarget;
        if (!trigger) return;
        const empId = trigger.getAttribute("data-emp-id") || "";
        const empName = trigger.getAttribute("data-emp-name") || "";
        const empDept = trigger.getAttribute("data-emp-dept") || "";
        const empPos = trigger.getAttribute("data-emp-pos") || "";
        const editAction = trigger.getAttribute("data-edit-url") || "";

        const form = document.getElementById("editEmployeeForm");
        if (form && editAction) form.action = editAction;

        const idInput = document.getElementById("editEmpId");
        const idDisplay = document.getElementById("editEmpIdDisplay");
        const nameInput = document.getElementById("editEmpName");
        const deptInput = document.getElementById("editEmpDept");
        const posInput = document.getElementById("editEmpPos");

        if (idInput) idInput.value = empId;
        if (idDisplay) idDisplay.value = empId;
        if (nameInput) nameInput.value = empName;
        if (deptInput) deptInput.value = empDept;
        if (posInput) posInput.value = empPos;
      });
    }

    const deleteModalEl = document.getElementById("deleteEmployeeModal");
    if (deleteModalEl) {
      deleteModalEl.addEventListener("show.bs.modal", (event) => {
        const trigger = event.relatedTarget;
        if (!trigger) return;
        const empId = trigger.getAttribute("data-emp-id") || "";
        const empName = trigger.getAttribute("data-emp-name") || "";
        const deleteUrl = trigger.getAttribute("data-delete-url") || "";

        const form = document.getElementById("deleteEmployeeForm");
        if (form && deleteUrl) form.action = deleteUrl;

        const idInput = document.getElementById("deleteEmpId");
        const label = document.getElementById("deleteEmpLabel");
        if (idInput) idInput.value = empId;
        if (label) label.textContent = `${empName} (${empId})`;
      });
    }

    const uploadModalEl = document.getElementById("uploadFaceModal");
    if (uploadModalEl) {
      uploadModalEl.addEventListener("show.bs.modal", (event) => {
        const trigger = event.relatedTarget;
        if (!trigger) return;
        const empId = trigger.getAttribute("data-emp-id") || "";
        const empName = trigger.getAttribute("data-emp-name") || "";
        const uploadUrl = trigger.getAttribute("data-upload-url") || "";

        const form = document.getElementById("uploadFaceForm");
        if (form && uploadUrl) form.action = uploadUrl;

        const targetSelect = document.getElementById("uploadEmpSelect");
        if (targetSelect && empId) {
          targetSelect.value = empId;
        }
        const badge = document.getElementById("uploadTargetEmployeeBadge");
        if (badge) {
          badge.textContent = empId ? `${empName} (${empId})` : "Select Employee";
        }
      });
    }

    // Drag & Drop Face Image Previewer (supports multiple upload widgets)
    document.querySelectorAll("[data-face-dropzone]").forEach((zone) => {
      const inputSel = zone.getAttribute("data-face-input");
      const gridSel = zone.getAttribute("data-face-preview");
      const countSel = zone.getAttribute("data-face-count");
      const fileInput = document.querySelector(inputSel);
      const previewGrid = document.querySelector(gridSel);
      const countLabel = document.querySelector(countSel);
      if (!fileInput || !previewGrid) return;

      let selectedFiles = [];

      const syncInputFiles = () => {
        const dt = new DataTransfer();
        selectedFiles.forEach((f) => dt.items.add(f));
        fileInput.files = dt.files;
        if (countLabel) {
          countLabel.textContent = `${selectedFiles.length} image(s) selected`;
        }
      };

      const renderPreviews = () => {
        previewGrid.innerHTML = "";
        selectedFiles.forEach((file, idx) => {
          const item = document.createElement("div");
          item.className = "face-preview-item";
          const img = document.createElement("img");
          img.alt = file.name;
          const reader = new FileReader();
          reader.onload = (ev) => {
            img.src = ev.target.result;
          };
          reader.readAsDataURL(file);

          const removeBtn = document.createElement("button");
          removeBtn.type = "button";
          removeBtn.className = "face-preview-remove";
          removeBtn.innerHTML = '<i class="fa-solid fa-xmark"></i>';
          removeBtn.title = "Remove image";
          removeBtn.addEventListener("click", (ev) => {
            ev.stopPropagation();
            selectedFiles.splice(idx, 1);
            syncInputFiles();
            renderPreviews();
          });

          item.appendChild(img);
          item.appendChild(removeBtn);
          previewGrid.appendChild(item);
        });
      };

      const addFiles = (fileList) => {
        Array.from(fileList).forEach((file) => {
          if (file.type && file.type.startsWith("image/")) {
            selectedFiles.push(file);
          }
        });
        syncInputFiles();
        renderPreviews();
      };

      zone.addEventListener("click", () => fileInput.click());
      zone.addEventListener("dragover", (e) => {
        e.preventDefault();
        zone.classList.add("dragover");
      });
      zone.addEventListener("dragleave", () => zone.classList.remove("dragover"));
      zone.addEventListener("drop", (e) => {
        e.preventDefault();
        zone.classList.remove("dragover");
        addFiles(e.dataTransfer.files);
      });
      fileInput.addEventListener("change", () => {
        selectedFiles = Array.from(fileInput.files || []).filter((f) =>
          f.type.startsWith("image/")
        );
        if (countLabel) {
          countLabel.textContent = `${selectedFiles.length} image(s) selected`;
        }
        renderPreviews();
      });
    });
  }

  /* ------------------------------------------------------------------------
     8. Live Camera Feed & Face Recognition Page Controls
     ------------------------------------------------------------------------ */
  function initCameraAndRecognition() {
    const streamImg = document.getElementById("liveCameraStream");
    const webcamVideo = document.getElementById("browserWebcamVideo");
    const camPlaceholder = document.getElementById("cameraOfflinePlaceholder");
    const camSelector = document.getElementById("cameraSourceSelect");
    const toggleFeedBtn = document.getElementById("toggleCameraFeedBtn");
    const browserCamBtn = document.getElementById("useBrowserWebcamBtn");
    const snapshotBtn = document.getElementById("captureSnapshotBtn");
    const statusPill = document.getElementById("cameraFeedStatusPill");
    let localStream = null;
    let feedPaused = false;

    const setStatusPill = (online, text) => {
      if (!statusPill) return;
      statusPill.innerHTML = `<span class="status-dot ${online ? "online" : "offline"}"></span><span>${text}</span>`;
    };

    if (streamImg) {
      streamImg.addEventListener("error", () => {
        if (!localStream && camPlaceholder) {
          streamImg.classList.add("d-none");
          camPlaceholder.classList.remove("d-none");
          setStatusPill(false, "Stream Standby / Awaiting Flask Feed");
        }
      });
      streamImg.addEventListener("load", () => {
        if (camPlaceholder) camPlaceholder.classList.add("d-none");
        streamImg.classList.remove("d-none");
        setStatusPill(true, "LIVE AI STREAM");
      });
    }

    if (camSelector && streamImg) {
      camSelector.addEventListener("change", () => {
        const baseSrc = streamImg.getAttribute("data-stream-base") || streamImg.src;
        const camIndex = camSelector.value;
        if (baseSrc) {
          const sep = baseSrc.includes("?") ? "&" : "?";
          streamImg.src = `${baseSrc.split("?")[0]}${sep}camera=${encodeURIComponent(camIndex)}&t=${Date.now()}`;
        }
        showToast(`Switched feed to Camera #${camIndex}`, "info");
      });
    }

    if (toggleFeedBtn && streamImg) {
      toggleFeedBtn.addEventListener("click", () => {
        feedPaused = !feedPaused;
        if (feedPaused) {
          streamImg.setAttribute("data-paused-src", streamImg.src);
          streamImg.classList.add("d-none");
          if (camPlaceholder) camPlaceholder.classList.remove("d-none");
          toggleFeedBtn.innerHTML = '<i class="fa-solid fa-play me-1"></i>Resume Feed';
          setStatusPill(false, "Feed Paused");
        } else {
          const prev = streamImg.getAttribute("data-paused-src") || streamImg.getAttribute("data-stream-base");
          if (prev) streamImg.src = prev;
          streamImg.classList.remove("d-none");
          if (camPlaceholder) camPlaceholder.classList.add("d-none");
          toggleFeedBtn.innerHTML = '<i class="fa-solid fa-pause me-1"></i>Pause Feed';
          setStatusPill(true, "LIVE AI STREAM");
        }
      });
    }

    if (browserCamBtn && webcamVideo) {
      browserCamBtn.addEventListener("click", async () => {
        if (localStream) {
          localStream.getTracks().forEach((t) => t.stop());
          localStream = null;
          webcamVideo.classList.add("d-none");
          if (streamImg) streamImg.classList.remove("d-none");
          browserCamBtn.innerHTML = '<i class="fa-solid fa-camera me-1"></i>Browser Cam';
          setStatusPill(true, "Flask Stream Mode");
          return;
        }
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
          showToast("Browser webcam API unavailable in this context.", "warning");
          return;
        }
        try {
          localStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
          webcamVideo.srcObject = localStream;
          webcamVideo.classList.remove("d-none");
          if (streamImg) streamImg.classList.add("d-none");
          if (camPlaceholder) camPlaceholder.classList.add("d-none");
          browserCamBtn.innerHTML = '<i class="fa-solid fa-stop me-1"></i>Stop Cam';
          setStatusPill(true, "Local Browser Webcam Active");
          showToast("Local browser camera connected.", "success");
        } catch (err) {
          showToast("Unable to access webcam: " + err.message, "danger");
        }
      });
    }

    if (snapshotBtn) {
      snapshotBtn.addEventListener("click", () => {
        const canvas = document.createElement("canvas");
        const activeVideo =
          webcamVideo && !webcamVideo.classList.contains("d-none") ? webcamVideo : null;
        const activeImg =
          streamImg && !streamImg.classList.contains("d-none") && streamImg.naturalWidth > 0
            ? streamImg
            : null;
        const source = activeVideo || activeImg;
        if (!source) {
          showToast("No active video frame available for snapshot.", "warning");
          return;
        }
        canvas.width = activeVideo ? activeVideo.videoWidth || 1040 : activeImg.naturalWidth;
        canvas.height = activeVideo ? activeVideo.videoHeight || 560 : activeImg.naturalHeight;
        const ctx = canvas.getContext("2d");
        ctx.drawImage(source, 0, 0, canvas.width, canvas.height);
        const link = document.createElement("a");
        link.href = canvas.toDataURL("image/png");
        link.download = `recognition_snapshot_${Date.now()}.png`;
        link.click();
        showToast("Snapshot captured and downloaded.", "success");
      });
    }

    // Recognition Log Row Selection -> Updates Detected Person Panel
    const recRows = document.querySelectorAll("[data-recognition-row]");
    recRows.forEach((row) => {
      row.addEventListener("click", () => {
        recRows.forEach((r) => r.classList.remove("table-active"));
        row.classList.add("table-active");

        const name = row.getAttribute("data-person-name") || "Unknown Person";
        const personId = row.getAttribute("data-person-id") || "UNKNOWN";
        const dept = row.getAttribute("data-department") || "Unassigned";
        const pos = row.getAttribute("data-position") || "Visitor / Unregistered";
        const type = row.getAttribute("data-person-type") || "UNKNOWN";
        const eventType = row.getAttribute("data-event-type") || "ENTRY";
        const conf = parseFloat(row.getAttribute("data-confidence") || "0");
        const time = row.getAttribute("data-time") || "--:--:--";
        const trackId = row.getAttribute("data-track-id") || "-";

        const setText = (id, val) => {
          const el = document.getElementById(id);
          if (el) el.textContent = val;
        };

        setText("detectedPersonName", name);
        setText("detectedPersonId", personId);
        setText("detectedPersonDept", dept);
        setText("detectedPersonPos", pos);
        setText("detectedPersonTime", time);
        setText("detectedTrackId", `#${trackId}`);
        setText("detectedEventDirection", eventType);

        const badge = document.getElementById("detectedStatusBadge");
        if (badge) {
          const isKnown = type.toUpperCase() === "KNOWN";
          badge.className = `badge rounded-pill ${isKnown ? "badge-soft-success" : "badge-soft-danger"}`;
          badge.textContent = isKnown ? "VERIFIED EMPLOYEE" : "UNKNOWN VISITOR";
        }

        const pct = Math.max(0, Math.min(100, Math.round(conf)));
        setText("confidenceScoreValue", `${pct}%`);
        const bar = document.getElementById("confidenceScoreBar");
        if (bar) {
          bar.style.width = `${pct}%`;
          bar.className = "progress-bar";
          if (pct >= 80) bar.classList.add("bg-success");
          else if (pct >= 55) bar.classList.add("bg-warning");
          else bar.classList.add("bg-danger");
        }
        const tierEl = document.getElementById("confidenceTierLabel");
        if (tierEl) {
          tierEl.textContent =
            pct >= 80 ? "High Match Confidence" : pct >= 55 ? "Moderate Confidence" : "Below Match Threshold";
        }
      });
    });
  }

  /* ------------------------------------------------------------------------
     9. Security Alerts Actions & Snapshot Modal
     ------------------------------------------------------------------------ */
  function initSecurityAlerts() {
    const snapModal = document.getElementById("alertSnapshotModal");
    if (snapModal) {
      snapModal.addEventListener("show.bs.modal", (event) => {
        const trigger = event.relatedTarget;
        if (!trigger) return;
        const imgUrl = trigger.getAttribute("data-snapshot-url") || "";
        const title = trigger.getAttribute("data-snapshot-title") || "Security Snapshot";
        const meta = trigger.getAttribute("data-snapshot-meta") || "";

        const titleEl = document.getElementById("alertSnapshotTitle");
        const metaEl = document.getElementById("alertSnapshotMeta");
        const imgEl = document.getElementById("alertSnapshotImage");

        if (titleEl) titleEl.textContent = title;
        if (metaEl) metaEl.textContent = meta;
        if (imgEl) imgEl.src = imgUrl;
      });
    }

    document.querySelectorAll("[data-alert-action]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const action = btn.getAttribute("data-alert-action");
        const url = btn.getAttribute("data-action-url");
        const row = btn.closest("tr");

        if (url && !url.startsWith("#")) {
          try {
            const resp = await fetch(url, {
              method: "POST",
              headers: { "X-Requested-With": "XMLHttpRequest" },
            });
            if (!resp.ok) throw new Error("Request failed");
          } catch (err) {
            showToast("Action queued locally; connect Flask endpoint to persist.", "info");
          }
        }

        if (row) {
          const newStatus = action === "acknowledge" ? "ACKNOWLEDGED" : "DISMISSED";
          row.setAttribute("data-status", newStatus);
          const statusCell = row.querySelector("[data-alert-status-badge]");
          if (statusCell) {
            statusCell.className =
              action === "acknowledge"
                ? "badge rounded-pill badge-soft-success"
                : "badge rounded-pill badge-soft-secondary";
            statusCell.textContent = newStatus;
          }
          row.querySelectorAll("[data-alert-action]").forEach((b) => (b.disabled = true));
          showToast(`Alert marked as ${newStatus}.`, action === "acknowledge" ? "success" : "secondary");
        }
      });
    });
  }

  /* ------------------------------------------------------------------------
     10. Occupancy Monitoring Chart.js Integration
     ------------------------------------------------------------------------ */
  let occupancyChartInstance = null;

  function renderOccupancyChart() {
    const canvas = document.getElementById("occupancyHourlyChart");
    if (!canvas || typeof Chart === "undefined") return;

    const isDark = document.documentElement.getAttribute("data-bs-theme") === "dark";
    const gridColor = isDark ? "rgba(148, 163, 184, 0.14)" : "rgba(15, 23, 42, 0.08)";
    const textColor = isDark ? "#cbd5e1" : "#475569";

    let labels = ["08:00", "09:00", "10:00", "11:00", "12:00", "13:00", "14:00", "15:00", "16:00", "17:00"];
    let entries = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
    let exits = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
    let occupancy = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0];

    try {
      if (canvas.dataset.labels) labels = JSON.parse(canvas.dataset.labels);
      if (canvas.dataset.entries) entries = JSON.parse(canvas.dataset.entries);
      if (canvas.dataset.exits) exits = JSON.parse(canvas.dataset.exits);
      if (canvas.dataset.occupancy) occupancy = JSON.parse(canvas.dataset.occupancy);
    } catch (_) {
      /* keep safe defaults */
    }

    if (occupancyChartInstance) {
      occupancyChartInstance.destroy();
    }

    occupancyChartInstance = new Chart(canvas, {
      type: "line",
      data: {
        labels,
        datasets: [
          {
            label: "Occupancy Inside",
            data: occupancy,
            borderColor: "#2563eb",
            backgroundColor: "rgba(37, 99, 235, 0.14)",
            fill: true,
            tension: 0.35,
            borderWidth: 2.5,
          },
          {
            label: "Entries",
            data: entries,
            borderColor: "#10b981",
            backgroundColor: "transparent",
            tension: 0.35,
            borderWidth: 2,
          },
          {
            label: "Exits",
            data: exits,
            borderColor: "#ef4444",
            backgroundColor: "transparent",
            borderDash: [5, 4],
            tension: 0.35,
            borderWidth: 2,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: {
            labels: { color: textColor, usePointStyle: true, boxWidth: 8 },
          },
        },
        scales: {
          x: {
            grid: { color: gridColor },
            ticks: { color: textColor },
          },
          y: {
            beginAtZero: true,
            grid: { color: gridColor },
            ticks: { color: textColor, precision: 0 },
          },
        },
      },
    });
  }

  /* ------------------------------------------------------------------------
     Bootstrap Initialization
     ------------------------------------------------------------------------ */
  document.addEventListener("DOMContentLoaded", () => {
    initThemeToggle();
    initSidebar();
    initLiveClock();
    initLoginPage();
    initTableFilters();
    initExportButtons();
    initEmployeeManagement();
    initCameraAndRecognition();
    initSecurityAlerts();
    renderOccupancyChart();

    document.addEventListener("ahr:themechange", () => {
      renderOccupancyChart();
    });
  });

  window.AHRApp = {
    showToast,
    applyTheme,
    exportTableToExcel,
    exportTableToCsv,
  };
})();
