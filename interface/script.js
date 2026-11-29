document.addEventListener("DOMContentLoaded", () => {

    // ==================================================
    // ELEMENTS
    // ==================================================

    const app = document.querySelector(".app-container");
    const sidebar = document.getElementById("sidebar");
    const toggleBtn = document.getElementById("sidebarToggle");
    const navLinks = document.querySelectorAll(".nav-link");
    const mainMap = document.querySelector(".main-map");

    // ==================================================
    // SIDEBAR TOGGLE
    // ==================================================

    toggleBtn?.addEventListener("click", () => {
        app?.classList.toggle(
            window.innerWidth <= 650
                ? "mobile-sidebar-open"
                : "sidebar-collapsed"
        );
    });

    // CLOSE MOBILE SIDEBAR

    document.addEventListener("click", event => {
        if (
            window.innerWidth <= 650 &&
            app?.classList.contains("mobile-sidebar-open") &&
            sidebar &&
            toggleBtn &&
            !sidebar.contains(event.target) &&
            !toggleBtn.contains(event.target)
        ) {
            app.classList.remove("mobile-sidebar-open");
        }
    });

    // ==================================================
    // NAVIGATION
    // ==================================================

    navLinks.forEach(link => {
        link.addEventListener("click", () => {
            navLinks.forEach(item => item.classList.remove("active"));

            link.classList.add("active");

            app?.classList.remove("mobile-sidebar-open");
        });
    });

    // ==================================================
    // TIMELINE IMAGE PREVIEW
    // ==================================================

    document.querySelectorAll(".timeline-card").forEach(card => {
        card.style.cursor = "pointer";

        card.addEventListener("click", () => {
            const thumbnail = card.querySelector("img");

            if (thumbnail && mainMap) {
                mainMap.src = thumbnail.src;
            }

            document.querySelectorAll(".timeline-card").forEach(item => {
                item.style.outline = "none";
            });

            card.style.outline = "2px solid #24bd7a";
        });
    });

    // ==================================================
    // MAP ZOOM
    // ==================================================

    let zoomLevel = 1;

    document.querySelectorAll(".map-controls button").forEach((button, index) => {
        button.addEventListener("click", () => {

            zoomLevel = index === 0
                ? Math.min(zoomLevel + 0.15, 2.5)
                : index === 1
                    ? Math.max(zoomLevel - 0.15, 1)
                    : 1;

            if (mainMap) {
                mainMap.style.transform = `scale(${zoomLevel})`;
                mainMap.style.transition = "transform 0.25s ease";
            }
        });
    });

    // ==================================================
    // DASHBOARD QUICK SEARCH
    // ==================================================

    const searchInput = document.querySelector(".search-box input");

    searchInput?.addEventListener("keydown", event => {
        if (event.key !== "Enter") return;

        const query = searchInput.value.toLowerCase().trim();

        const match = [...navLinks].find(link =>
            link.textContent.toLowerCase().includes(query)
        );

        if (match) {
            match.click();

            match.scrollIntoView({
                behavior: "smooth",
                block: "center"
            });
        }
    });

    // ==================================================
    // RESPONSIVE SIDEBAR
    // ==================================================

    window.addEventListener("resize", () => {
        if (!app) return;

        app.classList.remove(
            window.innerWidth <= 650
                ? "sidebar-collapsed"
                : "mobile-sidebar-open"
        );
    });

    // ==================================================
    // COMMON FUNCTIONS
    // ==================================================

    function updateText(id, value, fallback = "--") {
        const element = document.getElementById(id);

        if (element) {
            element.textContent =
                value !== null && value !== undefined
                    ? value
                    : fallback;
        }
    }

    function formatNumber(value) {
        const number = Number(value);

        return Number.isFinite(number)
            ? number.toLocaleString("en-IN")
            : "--";
    }

    // ==================================================
    // UPDATE MAP IMAGES
    // ==================================================

    function updateSatelliteImages(outputs) {
        if (!outputs) return;

        const timestamp = Date.now();

        const imageMap = {
            mainMap: outputs.vegetation_preview || outputs.ndvi_preview,
            timelineNDVI: outputs.ndvi_preview,
            timelineVegetation: outputs.vegetation_preview,
            researchNDVIMap: outputs.ndvi_preview,
            researchVegetationMap: outputs.vegetation_preview
        };

        Object.entries(imageMap).forEach(([id, url]) => {

            const image = id === "mainMap"
                ? mainMap
                : document.getElementById(id);

            if (image && url) {
                image.src = `${url}?t=${timestamp}`;
            }
        });
    }

    // ==================================================
    // UPDATE SATELLITE INFORMATION
    // ==================================================

    function updateSatelliteInfo(metadata) {
        if (!metadata) return;

        const location = metadata.location || {};

        const locationName = location.name ||
            (
                location.latitude != null &&
                location.longitude != null
                    ? `${location.latitude}, ${location.longitude}`
                    : "Location unavailable"
            );

        updateText("studyArea", locationName);
        updateText("mapLocation", locationName);
        updateText("coordinateSystem", metadata.crs);
        updateText("mapCRS", metadata.crs);

        updateText(
            "mapResolution",
            metadata.resolution
                ? `${metadata.resolution.map(value =>
                    Number(value).toFixed(2)
                ).join(" × ")} m`
                : "--"
        );

        updateText(
            "satelliteMission",
            metadata.mission || "Sentinel-2"
        );

        updateText(
            "satelliteProduct",
            metadata.product || "Level-2A"
        );

        updateText(
            "mapTitle",
            `${locationName} Vegetation Map`
        );

        updateText(
            "mapSubtitle",
            `${metadata.mission || "Sentinel-2"} | ${metadata.product || "Level-2A"}`
        );
    }

    // ==================================================
    // UPDATE VEGETATION STATISTICS
    // ==================================================

    function updateVegetationStats(vegetation) {
        if (!vegetation) return;

        const coverage = vegetation.coverage != null
            ? `${Number(vegetation.coverage).toFixed(2)}%`
            : "--";

        updateText("vegetationCoverage", coverage);
        updateText("validPixels", formatNumber(vegetation.valid_pixels));
        updateText("vegetationPixels", formatNumber(vegetation.vegetation_pixels));
        updateText("researchCoverage", coverage);
        updateText("researchValidPixels", formatNumber(vegetation.valid_pixels));
    }

    // ==================================================
    // LOAD RESEARCH STATISTICS
    // ==================================================

    let statsRequestVersion = 0;

    async function loadResearchStats() {
        const requestVersion = ++statsRequestVersion;

        try {
            const response = await fetch(
                `/api/research-stats?t=${Date.now()}`,
                { cache: "no-store" }
            );

            const data = await response.json();

            if (!response.ok || !data.success) {
                throw new Error(
                    data.error || "Statistics unavailable."
                );
            }

            if (requestVersion !== statsRequestVersion) return;

            console.log("Latest research data:", data);

            updateText(
                "meanNDVI",
                data.ndvi
                    ? Number(data.ndvi.mean).toFixed(4)
                    : "--"
            );

            updateText(
                "meanSAVI",
                data.savi
                    ? Number(data.savi.mean).toFixed(4)
                    : "--"
            );

            updateVegetationStats(data.vegetation);

            if (data.metadata) {
                updateSatelliteInfo(data.metadata);
            } else if (data.location) {
                updateText(
                    "studyArea",
                    data.location.name || "Location unavailable"
                );

                updateText(
                    "mapLocation",
                    data.location.name || "Location unavailable"
                );
            }

        } catch (error) {
            if (requestVersion === statsRequestVersion) {
                console.error("Research Analytics Error:", error);
            }
        }
    }

    // ==================================================
    // ANALYSIS HISTORY
    // ==================================================

    async function loadAnalysisHistory() {

        const historyList = document.getElementById("historyList");

        if (!historyList) return;

        try {
            const response = await fetch("/api/history", {
                cache: "no-store"
            });

            const data = await response.json();

            if (!response.ok || !data.success) {
                throw new Error(
                    data.error || "Unable to load analysis history."
                );
            }

            historyList.replaceChildren();

            if (!Array.isArray(data.history) || !data.history.length) {
                historyList.textContent =
                    "No analysis history available yet.";

                return;
            }

            data.history.forEach(record => {

                // HISTORY CARD

                const card = document.createElement("div");
                card.className = "upload-result-card";

                // LOCATION HEADING

                const heading = document.createElement("h3");

                heading.textContent =
                    record.location || "Unknown Location";

                // SUMMARY DETAILS

                const summary = document.createElement("div");

                const rows = [
                    ["Date", record.created_at],
                    ["Source", record.source],
                    ["Scene ID", record.scene_id || "Uploaded Data"],
                    [
                        "Mean NDVI",
                        record.ndvi?.mean != null
                            ? Number(record.ndvi.mean).toFixed(4)
                            : "--"
                    ],
                    [
                        "Mean SAVI",
                        record.savi?.mean != null
                            ? Number(record.savi.mean).toFixed(4)
                            : "--"
                    ],
                    [
                        "Vegetation Coverage",
                        record.vegetation?.coverage != null
                            ? `${record.vegetation.coverage}%`
                            : "--"
                    ],
                    [
                        "Valid Pixels",
                        record.vegetation?.valid_pixels != null
                            ? formatNumber(record.vegetation.valid_pixels)
                            : "--"
                    ]
                ];

                rows.forEach(([label, value]) => {
                    const row = document.createElement("p");

                    row.textContent = `${label}: ${value ?? "--"}`;

                    summary.appendChild(row);
                });

                // FULL DETAILS PANEL

                const detailsPanel = document.createElement("div");

                detailsPanel.hidden = true;

                detailsPanel.style.marginTop = "15px";

                const detailsHeading = document.createElement("h4");

                detailsHeading.textContent = "Complete Analysis Details";

                const detailsContent = document.createElement("pre");

                detailsContent.style.whiteSpace = "pre-wrap";
                detailsContent.style.overflowWrap = "anywhere";
                detailsContent.style.fontSize = "13px";
                detailsContent.style.padding = "12px";
                detailsContent.style.borderRadius = "6px";

                detailsContent.textContent = JSON.stringify(
                    {
                        metadata: record.metadata,
                        processing: record.processing,
                        ndvi_statistics: record.ndvi,
                        savi_statistics: record.savi,
                        vegetation_statistics: record.vegetation,
                        output_files: record.outputs
                    },
                    null,
                    2
                );

                detailsPanel.append(
                    detailsHeading,
                    detailsContent
                );

                // VIEW DETAILS BUTTON

                const viewButton = document.createElement("button");

                viewButton.type = "button";
                viewButton.textContent = "View Details";
                viewButton.style.marginRight = "10px";

                viewButton.addEventListener("click", () => {

                    detailsPanel.hidden = !detailsPanel.hidden;

                    viewButton.textContent = detailsPanel.hidden
                        ? "View Details"
                        : "Hide Details";
                });

                // DELETE BUTTON

                const deleteButton = document.createElement("button");

                deleteButton.type = "button";
                deleteButton.textContent = "Delete Record";

                deleteButton.addEventListener("click", async () => {

                    const confirmed = confirm(
                        "Are you sure you want to delete this history record?"
                    );

                    if (!confirmed) return;

                    deleteButton.disabled = true;
                    deleteButton.textContent = "Deleting...";

                    try {
                        const deleteResponse = await fetch(
                            `/api/history/${record.id}`,
                            {
                                method: "DELETE"
                            }
                        );

                        const deleteData = await deleteResponse.json();

                        if (!deleteResponse.ok || !deleteData.success) {
                            throw new Error(
                                deleteData.error || "Delete failed."
                            );
                        }

                        await loadAnalysisHistory();

                    } catch (error) {
                        alert(error.message);

                        deleteButton.disabled = false;
                        deleteButton.textContent = "Delete Record";
                    }
                });

                // ADD ELEMENTS

                card.append(
                    heading,
                    summary,
                    viewButton,
                    deleteButton,
                    detailsPanel
                );

                historyList.appendChild(card);
            });

        } catch (error) {
            historyList.textContent = error.message;

            console.error("Analysis History Error:", error);
        }
    }

    // ==================================================
    // INITIAL DATA LOAD
    // ==================================================

    loadResearchStats();
    loadAnalysisHistory();

    // ==================================================
    // LIVE SENTINEL-2 SATELLITE SEARCH
    // ==================================================

    const satelliteSearchForm =
        document.getElementById("satelliteSearchForm");

    const satelliteSearchButton =
        document.getElementById("satelliteSearchButton");

    const satelliteSearchStatus =
        document.getElementById("satelliteSearchStatus");

    const satelliteResultsList =
        document.getElementById("satelliteResultsList");

    const startDateInput =
        document.getElementById("startDate");

    const endDateInput =
        document.getElementById("endDate");

    // DEFAULT SEARCH DATES

    function formatDateInput(date) {
        const year = date.getFullYear();

        const month = String(date.getMonth() + 1).padStart(2, "0");

        const day = String(date.getDate()).padStart(2, "0");

        return `${year}-${month}-${day}`;
    }

    const today = new Date();

    const thirtyDaysAgo = new Date();

    thirtyDaysAgo.setDate(today.getDate() - 30);

    if (startDateInput && !startDateInput.value) {
        startDateInput.value = formatDateInput(thirtyDaysAgo);
    }

    if (endDateInput && !endDateInput.value) {
        endDateInput.value = formatDateInput(today);
    }

    if (startDateInput && endDateInput) {

        startDateInput.max = formatDateInput(today);
        endDateInput.max = formatDateInput(today);

        startDateInput.addEventListener("change", () => {

            endDateInput.min = startDateInput.value;

            if (endDateInput.value < startDateInput.value) {
                endDateInput.value = startDateInput.value;
            }
        });

        endDateInput.min = startDateInput.value;
    }

    // ==================================================
    // SATELLITE SCENE DOWNLOAD AND ANALYSIS
    // ==================================================

    async function downloadAndAnalyzeScene(scene, button) {

        if (!scene?.id) {
            updateText(
                "satelliteSearchStatus",
                "Invalid satellite scene ID."
            );

            return;
        }

        const originalText = button.textContent;

        button.disabled = true;
        button.textContent = "Downloading bands...";

        updateText(
            "satelliteSearchStatus",
            `Downloading B04 and B08 bands for ${scene.id}. Please wait...`
        );

        try {
            const response = await fetch("/api/satellite-download", {
                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({
                    scene_id: scene.id
                })
            });

            const data = await response.json();

            if (!response.ok || !data.success) {
                throw new Error(
                    data.error ||
                    "Satellite download or processing failed."
                );
            }

            button.textContent = "Analysis completed";

            updateText(
                "satelliteSearchStatus",
                data.message ||
                "Satellite scene downloaded and analyzed successfully."
            );

            // UPDATE DASHBOARD

            if (data.outputs) {
                updateSatelliteImages(data.outputs);
            }

            if (data.metadata) {
                updateSatelliteInfo(data.metadata);
            }

            // DISPLAY PROCESSING RESULTS

            displayUploadResults(data);

            // REFRESH ANALYTICS AND HISTORY

            await loadResearchStats();
            await loadAnalysisHistory();

            // SHOW RESULT SECTION

            const uploadResults =
                document.getElementById("uploadResults");

            if (uploadResults) {
                uploadResults.scrollIntoView({
                    behavior: "smooth",
                    block: "start"
                });
            }

            console.log("Downloaded Sentinel-2 Scene:", data);

        } catch (error) {

            button.disabled = false;
            button.textContent = originalText;

            updateText(
                "satelliteSearchStatus",
                `Download error: ${error.message}`
            );

            console.error("Satellite Download Error:", error);
        }
    }

    // ==================================================
    // CREATE SEARCH RESULT ELEMENT
    // ==================================================

    function createSearchResult(scene, index) {

        const card = document.createElement("div");

        card.className =
            "upload-result-card satellite-scene-card";

        const heading = document.createElement("h3");

        heading.textContent =
            `Satellite Scene ${index + 1}`;

        const details = document.createElement("div");

        details.className = "satellite-scene-details";

        const rows = [
            ["Scene ID", scene.id],
            ["Acquisition Date", scene.date],
            [
                "Cloud Cover",
                scene.cloud_cover != null
                    ? `${scene.cloud_cover}%`
                    : "Not available"
            ],
            ["Satellite", scene.platform || scene.constellation],
            ["Instrument", scene.instrument],
            ["Tile", scene.tile],
            ["Product Type", scene.product_type],
            ["Collection", scene.collection]
        ];

        rows.forEach(([label, value]) => {

            if (
                value === null ||
                value === undefined ||
                value === ""
            ) {
                return;
            }

            const row = document.createElement("p");

            const strong = document.createElement("strong");

            strong.textContent = `${label}: `;

            row.append(
                strong,
                document.createTextNode(String(value))
            );

            details.appendChild(row);
        });

        card.append(heading, details);

        if (Array.isArray(scene.assets) && scene.assets.length) {

            const assets = document.createElement("p");

            assets.textContent =
                `Available asset types: ${scene.assets.join(", ")}`;

            card.appendChild(assets);
        }

        // DOWNLOAD AND ANALYZE BUTTON

        const downloadButton = document.createElement("button");

        downloadButton.type = "button";

        downloadButton.className = "satellite-download-button";

        downloadButton.textContent =
            "Download B04/B08 & Analyze";

        downloadButton.style.cssText = `
            background: #24bd7a;
            color: #ffffff;
            border: none;
            padding: 11px 18px;
            border-radius: 6px;
            cursor: pointer;
            margin-top: 12px;
            font-weight: 600;
        `;

        downloadButton.addEventListener("click", () => {
            downloadAndAnalyzeScene(scene, downloadButton);
        });

        card.appendChild(downloadButton);

        return card;
    }

    // ==================================================
    // DISPLAY SATELLITE SEARCH RESULTS
    // ==================================================

    function displaySatelliteResults(data) {

        if (!satelliteResultsList) return;

        satelliteResultsList.replaceChildren();

        const results = Array.isArray(data.results)
            ? data.results
            : Array.isArray(data.features)
                ? data.features
                : [];

        updateText(
            "satelliteResultCount",
            String(results.length),
            "00"
        );

        if (!results.length) {

            const message = document.createElement("p");

            message.textContent =
                "No matching Sentinel-2 scenes found. Try another date range or increase cloud cover.";

            satelliteResultsList.appendChild(message);

            return;
        }

        results.forEach((scene, index) => {

            satelliteResultsList.appendChild(
                createSearchResult(scene, index)
            );
        });
    }

    // ==================================================
    // SEARCH SATELLITE DATA
    // ==================================================

    satelliteSearchForm?.addEventListener("submit", async event => {

        event.preventDefault();

        const location =
            document.getElementById("searchLocation")?.value.trim();

        const startDate = startDateInput?.value;

        const endDate = endDateInput?.value;

        const cloudCover =
            document.getElementById("cloudCover")?.value;

        if (!location || !startDate || !endDate) {

            updateText(
                "satelliteSearchStatus",
                "Please enter location and select both dates."
            );

            return;
        }

        if (startDate > endDate) {

            updateText(
                "satelliteSearchStatus",
                "Start date cannot be after end date."
            );

            return;
        }

        if (endDate > formatDateInput(new Date())) {

            updateText(
                "satelliteSearchStatus",
                "End date cannot be in the future."
            );

            return;
        }

        if (satelliteSearchButton) {
            satelliteSearchButton.disabled = true;
            satelliteSearchButton.textContent = "Searching...";
        }

        updateText(
            "satelliteSearchStatus",
            "Connecting to Copernicus Data Space and searching Sentinel-2 scenes..."
        );

        satelliteResultsList?.replaceChildren();

        updateText("satelliteResultCount", "00");

        try {
            const response = await fetch("/api/satellite-search", {

                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({
                    location: location,
                    start_date: startDate,
                    end_date: endDate,
                    cloud_cover: Number(cloudCover)
                })
            });

            const data = await response.json();

            if (!response.ok || !data.success) {
                throw new Error(
                    data.error || "Satellite search failed."
                );
            }

            displaySatelliteResults(data);

            const resultCount = Array.isArray(data.results)
                ? data.results.length
                : Array.isArray(data.features)
                    ? data.features.length
                    : 0;

            updateText(
                "satelliteSearchStatus",
                `Search completed successfully. ${resultCount} satellite scene(s) found for ${location}.`
            );

            console.log("Sentinel-2 Search Results:", data);

        } catch (error) {

            updateText(
                "satelliteSearchStatus",
                `Search error: ${error.message}`
            );

            console.error("Satellite Search Error:", error);

        } finally {

            if (satelliteSearchButton) {
                satelliteSearchButton.disabled = false;

                satelliteSearchButton.textContent =
                    "Search Satellite Data";
            }
        }
    });

    // ==================================================
    // SATELLITE TIFF UPLOAD
    // ==================================================

    const uploadForm = document.getElementById("uploadForm");

    const fileInput = document.getElementById("satelliteFiles");

    const selectedFiles = document.getElementById("selectedFiles");

    const uploadStatus = document.getElementById("uploadStatus");

    const uploadResults = document.getElementById("uploadResults");

    const uploadButton = document.getElementById("uploadButton");

    // SELECTED FILES

    fileInput?.addEventListener("change", () => {

        if (selectedFiles) {

            selectedFiles.textContent = fileInput.files.length
                ? [...fileInput.files]
                    .map(file => file.name)
                    .join(", ")
                : "No files selected";
        }
    });

    // ==================================================
    // RESULT ROW
    // ==================================================

    function addResultRow(container, label, value) {

        const row = document.createElement("p");

        row.textContent =
            `${label}: ${value ?? "Not available"}`;

        container.appendChild(row);
    }

    // ==================================================
    // DISPLAY UPLOAD OR COPERNICUS RESULTS
    // ==================================================

    function displayUploadResults(data) {

        if (!uploadResults) return;

        uploadResults.replaceChildren();

        const metadata = data.metadata || {};

        const location = metadata.location || {};

        const processing = data.processing || {};

        const outputs = data.outputs || {};

        updateSatelliteImages(outputs);

        updateSatelliteInfo(metadata);

        // PROCESSING REPORT

        const card = document.createElement("div");

        card.className = "upload-result-card";

        const heading = document.createElement("h3");

        heading.textContent =
            data.source === "copernicus_download"
                ? "Sentinel-2 Download & Processing Report"
                : "Satellite Processing Report";

        card.appendChild(heading);

        if (data.scene_id) {
            addResultRow(card, "Selected Scene", data.scene_id);
        }

        addResultRow(card, "Study Area", location.name);
        addResultRow(card, "Country", location.country);
        addResultRow(card, "State", location.state);
        addResultRow(card, "City", location.city);
        addResultRow(card, "Latitude", location.latitude);
        addResultRow(card, "Longitude", location.longitude);

        addResultRow(
            card,
            "Dimensions",
            `${metadata.width ?? "--"} × ${metadata.height ?? "--"} px`
        );

        addResultRow(card, "CRS", metadata.crs);
        addResultRow(card, "Bands", metadata.bands);

        addResultRow(
            card,
            "Resolution",
            metadata.resolution?.join(" × ")
        );

        addResultRow(
            card,
            "Valid Pixels",
            formatNumber(processing.valid_pixels)
        );

        addResultRow(
            card,
            "Invalid Pixels",
            formatNumber(processing.invalid_pixels)
        );

        addResultRow(
            card,
            "Reflectance Scale Assumption",
            processing.reflectance_scale_assumption
        );

        uploadResults.appendChild(card);

        // ==================================================
        // NDVI PREVIEW
        // ==================================================

        if (outputs.ndvi_preview) {

            const previewCard = document.createElement("div");

            previewCard.className = "upload-result-card";

            const previewHeading = document.createElement("h3");

            previewHeading.textContent = "NDVI Vegetation Map";

            const previewImage = document.createElement("img");

            previewImage.src =
                `${outputs.ndvi_preview}?t=${Date.now()}`;

            previewImage.alt = "Generated NDVI Map";

            previewImage.style.width = "100%";
            previewImage.style.maxWidth = "800px";
            previewImage.style.height = "auto";
            previewImage.style.display = "block";
            previewImage.style.marginTop = "12px";
            previewImage.style.borderRadius = "8px";

            previewImage.onerror = () => {
                previewHeading.textContent =
                    "NDVI Preview Unavailable";
            };

            previewCard.append(
                previewHeading,
                previewImage
            );

            uploadResults.appendChild(previewCard);
        }

        // ==================================================
        // VEGETATION PREVIEW
        // ==================================================

        if (outputs.vegetation_preview) {

            const vegetationCard = document.createElement("div");

            vegetationCard.className = "upload-result-card";

            const vegetationHeading = document.createElement("h3");

            vegetationHeading.textContent =
                "Vegetation Classification Map";

            const vegetationImage = document.createElement("img");

            vegetationImage.src =
                `${outputs.vegetation_preview}?t=${Date.now()}`;

            vegetationImage.alt =
                "Vegetation Classification Map";

            vegetationImage.style.width = "100%";
            vegetationImage.style.maxWidth = "800px";
            vegetationImage.style.height = "auto";
            vegetationImage.style.display = "block";
            vegetationImage.style.marginTop = "12px";
            vegetationImage.style.borderRadius = "8px";

            vegetationCard.append(
                vegetationHeading,
                vegetationImage
            );

            uploadResults.appendChild(vegetationCard);
        }

        // ==================================================
        // DOWNLOAD LINKS
        // ==================================================

        if (Object.keys(outputs).length) {

            const outputCard = document.createElement("div");

            outputCard.className = "upload-result-card";

            const outputHeading = document.createElement("h3");

            outputHeading.textContent =
                "Generated Satellite Outputs";

            outputCard.appendChild(outputHeading);

            Object.entries(outputs).forEach(([name, url]) => {

                if (!url) return;

                const link = document.createElement("a");

                link.href = url;

                link.textContent =
                    `Download ${name.toUpperCase()} ${name.includes("preview") ? "PNG" : "TIFF"}`;

                link.target = "_blank";

                link.rel = "noopener";

                link.style.display = "block";
                link.style.margin = "8px 0";

                outputCard.appendChild(link);
            });

            uploadResults.appendChild(outputCard);
        }

        // LOCATION NOTE

        if (location.message) {
            addResultRow(
                uploadResults,
                "Location Note",
                location.message
            );
        }
    }

    // ==================================================
    // TIFF UPLOAD REQUEST
    // ==================================================

    uploadForm?.addEventListener("submit", async event => {

        event.preventDefault();

        if (!fileInput?.files.length) {

            if (uploadStatus) {
                uploadStatus.textContent =
                    "Please select TIFF files first.";
            }

            return;
        }

        const formData = new FormData(uploadForm);

        if (uploadButton) {
            uploadButton.disabled = true;
        }

        if (uploadStatus) {
            uploadStatus.textContent =
                "Uploading and processing satellite data...";
        }

        uploadResults?.replaceChildren();

        try {
            const response = await fetch("/upload", {

                method: "POST",

                body: formData
            });

            const data = await response.json();

            if (!response.ok || !data.success) {
                throw new Error(
                    data.error || "Satellite processing failed."
                );
            }

            if (uploadStatus) {
                uploadStatus.textContent =
                    data.message ||
                    "Satellite image processed successfully.";
            }

            // DISPLAY RESULTS

            displayUploadResults(data);

            // REFRESH ANALYTICS AND HISTORY

            await loadResearchStats();

            await loadAnalysisHistory();

        } catch (error) {

            if (uploadStatus) {
                uploadStatus.textContent =
                    `Upload error: ${error.message}`;
            }

            console.error("Satellite Upload Error:", error);

        } finally {

            if (uploadButton) {
                uploadButton.disabled = false;
            }
        }
    });

    // EARTHINSIGHT INITIALIZED

    console.log("EarthInsight initialized.");

});