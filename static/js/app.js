// State variables
let currentData = null;
let equityChartInstance = null;
let currentActiveTab = "positions"; // "positions" or "history"

// Modal controls
let selectedTradeCity = null;
let selectedTradeQuestion = null;
let selectedTradeOutcome = null;
let selectedTradePrice = 0;
let selectedTradeAgentProb = 0.5;

// Load dashboard on start
document.addEventListener("DOMContentLoaded", () => {
    fetchDashboardData();
    setupEventListeners();
    
    // Poll every 10 seconds to keep UI fresh
    setInterval(fetchDashboardData, 10000);
});

function setupEventListeners() {
    // Top Controls
    document.getElementById("btn-scan").addEventListener("click", triggerScan);
    document.getElementById("btn-tick").addEventListener("click", triggerTick);
    document.getElementById("btn-auto-trade").addEventListener("click", toggleAutoTrade);
    document.getElementById("btn-reset").addEventListener("click", resetPortfolio);

    // Tab buttons
    document.getElementById("tab-positions").addEventListener("click", () => switchTab("positions"));
    document.getElementById("tab-history").addEventListener("click", () => switchTab("history"));

    // Modal Close
    document.querySelector(".close-btn").addEventListener("click", hideTradeModal);
    document.getElementById("btn-cancel-trade").addEventListener("click", hideTradeModal);
    document.getElementById("btn-submit-trade").addEventListener("click", submitManualTrade);

    // Amount input calculations
    document.getElementById("trade-amount").addEventListener("input", updateModalQuantity);
}

function showNotification(message, type = "info") {
    const banner = document.getElementById("notification-banner");
    banner.className = `notification-banner ${type} show`;
    
    const icons = {
        success: "✓",
        error: "✗",
        info: "ℹ"
    };
    
    banner.innerHTML = `<span>${icons[type] || ""}</span> <span>${message}</span>`;
    
    setTimeout(() => {
        banner.classList.remove("show");
    }, 4000);
}

function switchTab(tabName) {
    currentActiveTab = tabName;
    document.getElementById("tab-positions").classList.toggle("active", tabName === "positions");
    document.getElementById("tab-history").classList.toggle("active", tabName === "history");
    
    document.getElementById("table-positions-view").style.display = tabName === "positions" ? "table" : "none";
    document.getElementById("table-history-view").style.display = tabName === "history" ? "table" : "none";
}

async function fetchDashboardData() {
    try {
        const response = await fetch("/api/dashboard");
        if (!response.ok) throw new Error("API error");
        currentData = await response.json();
        renderDashboard();
    } catch (error) {
        console.error("Error fetching dashboard data:", error);
        showNotification("Failed to connect to backend server.", "error");
    }
}

async function triggerScan() {
    const btn = document.getElementById("btn-scan");
    btn.disabled = true;
    btn.innerHTML = "🌀 Scanning...";
    try {
        const response = await fetch("/api/scan", { method: "POST" });
        if (response.ok) {
            showNotification("Market scan completed. Weather and pricing updated.", "success");
            await fetchDashboardData();
        } else {
            throw new Error("Scan failed");
        }
    } catch (e) {
        showNotification("Failed to trigger agent scan.", "error");
    } finally {
        btn.disabled = false;
        btn.innerHTML = "🔍 Scan Markets";
    }
}

async function triggerTick() {
    const btn = document.getElementById("btn-tick");
    btn.disabled = true;
    btn.innerHTML = "⏳ Resolving & Advancing...";
    try {
        const response = await fetch("/api/tick", { method: "POST" });
        if (response.ok) {
            const res = await response.json();
            let msg = `Advanced simulation. resolved ${res.resolved_trades} positions.`;
            if (res.resolved_pnl !== 0) {
                msg += ` PnL: $${res.resolved_pnl >= 0 ? "+" : ""}${res.resolved_pnl.toFixed(2)}`;
            }
            if (res.auto_trades_placed > 0) {
                msg += ` Auto-placed ${res.auto_trades_placed} Kelly bets.`;
            }
            showNotification(msg, res.resolved_pnl >= 0 ? "success" : "info");
            await fetchDashboardData();
        } else {
            throw new Error("Tick failed");
        }
    } catch (e) {
        showNotification("Failed to advance simulation.", "error");
    } finally {
        btn.disabled = false;
        btn.innerHTML = "⏭ Next Day (Resolve)";
    }
}

async function toggleAutoTrade() {
    try {
        const response = await fetch("/api/toggle_auto", { method: "POST" });
        if (response.ok) {
            const data = await response.json();
            showNotification(data.auto_trade ? "Auto-Trading Agent activated!" : "Auto-Trading deactivated.", "info");
            await fetchDashboardData();
        }
    } catch (e) {
        showNotification("Failed to toggle Auto-Trading.", "error");
    }
}

async function resetPortfolio() {
    if (!confirm("Are you sure you want to reset the portfolio balance to $10,000 and clear history?")) return;
    try {
        const response = await fetch("/api/reset", { method: "POST" });
        if (response.ok) {
            showNotification("Portfolio reset successful.", "success");
            await fetchDashboardData();
        }
    } catch (e) {
        showNotification("Failed to reset portfolio.", "error");
    }
}

function renderDashboard() {
    if (!currentData) return;

    // 1. Update stats indicators
    document.getElementById("val-equity").innerText = `$${currentData.equity.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}`;
    document.getElementById("val-cash").innerText = `$${currentData.cash.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}`;
    document.getElementById("val-exposure").innerText = `$${currentData.open_exposure.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}`;
    
    const pnlVal = document.getElementById("val-pnl");
    pnlVal.innerText = `$${currentData.total_pnl >= 0 ? "+" : ""}${currentData.total_pnl.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}`;
    pnlVal.className = `stat-value ${currentData.total_pnl >= 0 ? "positive" : "negative"}`;

    const pnlSub = document.getElementById("sub-pnl");
    const pnlPct = (currentData.total_pnl / 10000.0) * 100;
    pnlSub.innerText = `${pnlPct >= 0 ? "+" : ""}${pnlPct.toFixed(1)}% total ROI`;
    pnlSub.className = `stat-sub ${pnlPct >= 0 ? "positive" : "negative"}`;

    document.getElementById("val-winrate").innerText = `${currentData.win_rate}%`;
    document.getElementById("sub-winrate").innerText = `Across ${currentData.total_trades} resolved bets`;

    // Update Auto-Trade Button Styling
    const autoBtn = document.getElementById("btn-auto-trade");
    if (currentData.auto_trade) {
        autoBtn.innerText = "🤖 Auto-Trading: ON";
        autoBtn.className = "btn btn-toggle active";
    } else {
        autoBtn.innerText = "🤖 Auto-Trading: OFF";
        autoBtn.className = "btn btn-toggle";
    }

    // Update Sim Date Display
    document.getElementById("sim-date").innerText = currentData.current_date;

    // 2. Render Cities Grid
    renderCitiesGrid();

    // 3. Render Charts
    renderCharts();

    // 4. Render Active Positions
    renderActivePositions();

    // 5. Render Transaction History
    renderTransactionHistory();

    // 6. Update Risk Panel details
    renderRiskPanel();
}

function renderCitiesGrid() {
    const grid = document.getElementById("cities-grid");
    grid.innerHTML = "";

    currentData.cities.forEach(city => {
        const hasPosition = currentData.positions.some(p => p.question === city.market.question);
        
        const card = document.createElement("div");
        card.className = "panel city-card";
        
        // Setup Recommendation Badge styling
        let recBadgeClass = "NO_BET";
        let recText = "NO BET SUGGESTED";
        if (city.agent.recommendation === "YES") {
            recBadgeClass = "YES";
            recText = "BUY YES CONTRACTS";
        } else if (city.agent.recommendation === "NO") {
            recBadgeClass = "NO";
            recText = "BUY NO CONTRACTS";
        }

        // Setup condition emoji
        const emojiMap = {
            "clear": "☀️",
            "clouds": "⛅",
            "rain": "🌧️",
            "snow": "❄️",
            "mist": "🌫️"
        };
        const emoji = emojiMap[city.weather.conditions.toLowerCase()] || "🌤️";

        card.innerHTML = `
            <div class="city-header">
                <div class="city-name">
                    <h3>${city.name}</h3>
                    <p>Scraped via ${city.weather.source.toUpperCase()}</p>
                </div>
                <div class="weather-badge">
                    <span>${emoji}</span>
                    <span>${city.weather.temp}°C</span>
                </div>
            </div>

            <div class="weather-brief">
                <div class="weather-stat-item">
                    <div class="weather-stat-label">High/Low</div>
                    <div class="weather-stat-val">${city.weather.max_temp}° / ${city.weather.min_temp}°C</div>
                </div>
                <div class="weather-stat-item">
                    <div class="weather-stat-label">Rain Prob</div>
                    <div class="weather-stat-val">${city.weather.rain_chance}%</div>
                </div>
                <div class="weather-stat-item">
                    <div class="weather-stat-label">Wind</div>
                    <div class="weather-stat-val">${city.weather.wind} km/h</div>
                </div>
            </div>

            <div class="market-box">
                <div class="market-question">${city.market.question}</div>
                <div class="odds-progress-container">
                    <div class="odds-labels">
                        <span>YES: $${city.market.price_yes.toFixed(2)}</span>
                        <span>NO: $${city.market.price_no.toFixed(2)}</span>
                    </div>
                    <div class="odds-bar-bg">
                        <div class="odds-bar-fill" style="width: ${city.market.price_yes * 100}%"></div>
                    </div>
                    <div style="font-size: 0.65rem; color: var(--text-muted); display:flex; justify-content:space-between; margin-top:2px;">
                        <span>Vol: $${city.market.volume.toLocaleString()}</span>
                        <span>Liquidity: $${city.market.liquidity.toLocaleString()}</span>
                    </div>
                </div>
            </div>

            <div class="recommendation-box">
                <div class="rec-header">
                    <div class="rec-label">Model Recommendation</div>
                    <div class="rec-decision-badge ${recBadgeClass}">${recText}</div>
                </div>
                <div class="rec-row">
                    <span>Model Probability:</span>
                    <strong>${(city.agent.prob * 100).toFixed(0)}%</strong>
                </div>
                <div class="rec-row">
                    <span>Expected Edge / EV:</span>
                    <strong style="color: ${city.agent.expected_value >= 0 ? "var(--color-success)" : "var(--color-danger)"}">
                        ${city.agent.expected_value >= 0 ? "+" : ""}${(city.agent.expected_value * 100).toFixed(1)}% EV
                    </strong>
                </div>
                <div class="rec-row">
                    <span>Kelly Bet Size:</span>
                    <strong>${(city.agent.kelly_fraction * 100).toFixed(1)}% ($${city.agent.suggested_stake.toFixed(2)})</strong>
                </div>
                <div class="rec-reason">${city.agent.reasoning}</div>
            </div>

            <div class="card-actions">
                <button class="btn btn-success btn-small" onclick="openManualTradeModal('${city.name}', '${city.market.question}', 'YES', ${city.market.price_yes}, ${city.agent.prob})" ${hasPosition ? "disabled" : ""}>
                    Buy YES
                </button>
                <button class="btn btn-danger btn-small" onclick="openManualTradeModal('${city.name}', '${city.market.question}', 'NO', ${city.market.price_no}, ${city.agent.prob})" ${hasPosition ? "disabled" : ""}>
                    Buy NO
                </button>
            </div>
        `;

        grid.appendChild(card);
    });
}

function openManualTradeModal(city, question, outcome, price, agentProb) {
    selectedTradeCity = city;
    selectedTradeQuestion = question;
    selectedTradeOutcome = outcome;
    selectedTradePrice = price;
    selectedTradeAgentProb = agentProb;

    // Populate modal inputs
    document.getElementById("modal-city-name").innerText = city;
    document.getElementById("modal-market-question").innerText = question;
    document.getElementById("modal-price").innerText = `$${price.toFixed(2)}`;
    document.getElementById("modal-outcome-badge").innerText = outcome;
    document.getElementById("modal-outcome-badge").className = `pos-outcome-badge ${outcome}`;
    
    // Set recommended stake as default input
    const cityData = currentData.cities.find(c => c.name === city);
    let defaultStake = 100.0;
    if (cityData && cityData.agent.suggested_outcome === outcome) {
        defaultStake = cityData.agent.suggested_stake || 100.0;
    }
    
    // Cap default stake to available cash
    defaultStake = Math.min(defaultStake, currentData.cash);
    if (defaultStake < 5.0) defaultStake = 5.0;

    document.getElementById("trade-amount").value = defaultStake.toFixed(2);
    updateModalQuantity();

    document.getElementById("trade-modal").style.display = "flex";
}

function hideTradeModal() {
    document.getElementById("trade-modal").style.display = "none";
}

function updateModalQuantity() {
    const amount = parseFloat(document.getElementById("trade-amount").value) || 0;
    const contracts = amount / selectedTradePrice;
    document.getElementById("modal-contracts-qty").innerText = contracts.toFixed(2);
    
    const confirmBtn = document.getElementById("btn-submit-trade");
    if (amount > currentData.cash) {
        document.getElementById("modal-warning-text").style.display = "block";
        document.getElementById("modal-warning-text").innerText = `⚠️ Amount exceeds available cash ($${currentData.cash.toFixed(2)})`;
        confirmBtn.disabled = true;
    } else if (amount < 5.0) {
        document.getElementById("modal-warning-text").style.display = "block";
        document.getElementById("modal-warning-text").innerText = "⚠️ Minimum trade amount is $5.00";
        confirmBtn.disabled = true;
    } else {
        document.getElementById("modal-warning-text").style.display = "none";
        confirmBtn.disabled = false;
    }
}

async function submitManualTrade() {
    const amount = parseFloat(document.getElementById("trade-amount").value);
    if (isNaN(amount) || amount <= 0) return;

    try {
        const response = await fetch("/api/trade", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                city: selectedTradeCity,
                question: selectedTradeQuestion,
                outcome: selectedTradeOutcome,
                price: selectedTradePrice,
                amount: amount,
                agent_prob: selectedTradeAgentProb
            })
        });

        if (response.ok) {
            showNotification(`Bought contracts for ${selectedTradeCity} successfully.`, "success");
            hideTradeModal();
            await fetchDashboardData();
        } else {
            const err = await response.json();
            showNotification(err.error || "Trade failed.", "error");
        }
    } catch (e) {
        showNotification("Network error executing trade.", "error");
    }
}

async function hedgePosition(positionId, oppositePrice) {
    if (!confirm("Are you sure you want to hedge this position? This will buy opposite contracts to lock in a risk-free profit/loss.")) return;
    try {
        const response = await fetch("/api/hedge", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                position_id: positionId,
                opposite_price: oppositePrice
            })
        });

        if (response.ok) {
            const res = await response.json();
            showNotification(`Position hedged. Locked in PnL: $${res.locked_pnl.toFixed(2)}`, "success");
            await fetchDashboardData();
        } else {
            const err = await response.json();
            showNotification(err.error || "Hedge failed.", "error");
        }
    } catch (e) {
        showNotification("Failed to execute hedge.", "error");
    }
}

async function closePosition(positionId) {
    if (!confirm("Are you sure you want to sell/close this position at the current market price?")) return;
    try {
        const response = await fetch("/api/close", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                position_id: positionId
            })
        });

        if (response.ok) {
            const res = await response.json();
            showNotification(`Position closed. Realized PnL: $${res.pnl >= 0 ? "+" : ""}${res.pnl.toFixed(2)}`, "success");
            await fetchDashboardData();
        } else {
            const err = await response.json();
            showNotification(err.error || "Failed to close position.", "error");
        }
    } catch (e) {
        showNotification("Failed to close position.", "error");
    }
}

function renderActivePositions() {
    const tbody = document.querySelector("#table-positions-view tbody");
    tbody.innerHTML = "";

    if (currentData.positions.length === 0) {
        tbody.innerHTML = `<tr><td colspan="8" style="text-align: center; color: var(--text-muted);">No active trading positions. Run a scan and place a bet!</td></tr>`;
        return;
    }

    currentData.positions.forEach(pos => {
        // Find current price from cities cache
        const cityData = currentData.cities.find(c => c.name === pos.city);
        let currentPrice = pos.purchase_price;
        let oppositePrice = 1.0 - pos.purchase_price;
        
        if (cityData) {
            currentPrice = pos.outcome === "YES" ? cityData.market.price_yes : cityData.market.price_no;
            oppositePrice = pos.outcome === "YES" ? cityData.market.price_no : cityData.market.price_yes;
        }

        const currentValue = pos.quantity * currentPrice;
        let pnl = currentValue - pos.invested;
        
        // If already hedged, PnL is locked-in
        if (pos.hedged) {
            pnl = pos.quantity - pos.invested; // Pays out exactly $1.00 per contract
        }

        const tr = document.createElement("tr");
        tr.innerHTML = `
            <td><strong>${pos.city}</strong></td>
            <td><span class="pos-outcome-badge ${pos.outcome}">${pos.outcome}</span></td>
            <td>$${pos.purchase_price.toFixed(2)}</td>
            <td>$${currentPrice.toFixed(2)}</td>
            <td>${pos.quantity.toFixed(1)}</td>
            <td>$${pos.invested.toFixed(2)}</td>
            <td class="pnl-badge ${pnl >= 0 ? "positive" : "negative"}">$${pnl >= 0 ? "+" : ""}${pnl.toFixed(2)}</td>
            <td class="hedge-cell">
                ${pos.hedged ? 
                    `<span class="badge-outline hedged">Hedged ✓</span>` : 
                    `<button class="btn btn-success btn-small" style="background: linear-gradient(135deg, #d97706, #f59e0b);" onclick="hedgePosition('${pos.id}', ${oppositePrice})">Hedge</button>`
                }
                <button class="btn btn-danger btn-small" onclick="closePosition('${pos.id}')">Sell</button>
            </td>
        `;
        tbody.appendChild(tr);
    });
}

function renderTransactionHistory() {
    const tbody = document.querySelector("#table-history-view tbody");
    tbody.innerHTML = "";

    // Reverse history to show newest first
    const reversedHistory = [...currentData.history].reverse();

    if (reversedHistory.length === 0) {
        tbody.innerHTML = `<tr><td colspan="7" style="text-align: center; color: var(--text-muted);">No transaction history yet.</td></tr>`;
        return;
    }

    reversedHistory.forEach(tx => {
        const date = new Date(tx.timestamp).toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'}) + " " + new Date(tx.timestamp).toLocaleDateString();
        
        // Format PnL column
        let pnlText = "-";
        let pnlClass = "";
        if (tx.action === "RESOLVE" || tx.action.startsWith("SELL_")) {
            pnlText = `$${tx.pnl >= 0 ? "+" : ""}${tx.pnl.toFixed(2)}`;
            pnlClass = tx.pnl >= 0 ? "positive" : "negative";
        }

        const tr = document.createElement("tr");
        tr.innerHTML = `
            <td>${date}</td>
            <td><strong>${tx.city}</strong></td>
            <td><span class="badge-outline">${tx.action}</span></td>
            <td>$${tx.price.toFixed(2)}</td>
            <td>${tx.quantity.toFixed(1)}</td>
            <td>$${tx.amount.toFixed(2)}</td>
            <td class="pnl-badge ${pnlClass}">${pnlText}</td>
        `;
        tbody.appendChild(tr);
    });
}

function renderRiskPanel() {
    const riskStats = document.getElementById("risk-stats-breakdown");
    riskStats.innerHTML = "";

    if (currentData.positions.length === 0) {
        riskStats.innerHTML = `<div style="text-align: center; color: var(--text-muted); font-size: 0.8rem; padding: 1rem 0;">No active portfolio risk.</div>`;
        return;
    }

    // 1. Exposure by city calculations
    const exposureMap = {};
    let totalExposure = 0;
    currentData.positions.forEach(pos => {
        exposureMap[pos.city] = (exposureMap[pos.city] || 0) + pos.invested;
        totalExposure += pos.invested;
    });

    let html = `<div style="margin-bottom: 1.25rem;">
        <h4 style="font-size: 0.8rem; text-transform: uppercase; color: var(--text-secondary); margin-bottom: 0.5rem;">Exposure Allocation:</h4>
    `;
    
    for (const [city, amount] of Object.entries(exposureMap)) {
        const pct = (amount / totalExposure) * 100;
        html += `
            <div style="margin-bottom: 0.5rem;">
                <div style="display:flex; justify-content:space-between; font-size: 0.8rem; margin-bottom: 0.2rem;">
                    <span>${city}</span>
                    <span>$${amount.toFixed(2)} (${pct.toFixed(0)}%)</span>
                </div>
                <div class="odds-bar-bg" style="height: 6px; background: rgba(255,255,255,0.03);">
                    <div class="odds-bar-fill" style="width: ${pct}%; background: linear-gradient(to right, var(--accent-purple), var(--accent-blue));"></div>
                </div>
            </div>
        `;
    }
    html += `</div>`;

    // 2. Correlation Risk Warnings
    let warning = "";
    // If NYC and London are both YES, or if we have too much exposure to one city
    const maxExpPct = 0.40; // Max 40% in a single city
    for (const [city, amount] of Object.entries(exposureMap)) {
        const pct = amount / (currentData.cash + totalExposure);
        if (pct > maxExpPct) {
            warning += `<div style="background: rgba(245, 158, 11, 0.08); border: 1px solid rgba(245, 158, 11, 0.2); border-radius: 8px; padding: 0.6rem; margin-bottom: 0.5rem; font-size: 0.75rem; color: #f59e0b;">
                ⚠️ <strong>High Concentration Risk:</strong> Exposure to ${city} is ${(pct * 100).toFixed(0)}% of total portfolio equity. Consider selling or hedging to diversify.
            </div>`;
        }
    }

    // Correlation warning (e.g. European cities: Paris & London are weather correlated)
    const hasLondon = currentData.positions.some(p => p.city.includes("London"));
    const hasParis = currentData.positions.some(p => p.city.includes("Paris"));
    if (hasLondon && hasParis) {
        warning += `<div style="background: rgba(59, 130, 246, 0.08); border: 1px solid rgba(59, 130, 246, 0.2); border-radius: 8px; padding: 0.6rem; margin-bottom: 0.5rem; font-size: 0.75rem; color: #93c5fd;">
            ℹ️ <strong>Correlation Alert:</strong> You hold active positions in London and Paris. Weather in these geographic neighbors is 75%+ correlated.
        </div>`;
    }

    if (warning) {
        html += `<h4 style="font-size: 0.8rem; text-transform: uppercase; color: var(--text-secondary); margin-bottom: 0.5rem;">Risk Alerts:</h4>` + warning;
    } else {
        html += `<div style="background: rgba(16, 185, 129, 0.08); border: 1px solid rgba(16, 185, 129, 0.2); border-radius: 8px; padding: 0.6rem; font-size: 0.75rem; color: #34d399;">
            ✓ <strong>Portfolio Risk Normal:</strong> Positions are well-diversified. Total concentration is below limits.
        </div>`;
    }

    riskStats.innerHTML = html;
}

function renderCharts() {
    const ctx = document.getElementById("equity-chart").getContext("2d");
    
    // Prepare labels (Day 0, Day 1, etc.)
    const labels = currentData.equity_history.map((h, i) => `Day ${i}`);
    const dataPoints = currentData.equity_history.map(h => h.equity);

    if (equityChartInstance) {
        equityChartInstance.data.labels = labels;
        equityChartInstance.data.datasets[0].data = dataPoints;
        equityChartInstance.update();
        return;
    }

    // Create gradient fill for chart line
    const gradient = ctx.createLinearGradient(0, 0, 0, 300);
    gradient.addColorStop(0, "rgba(59, 130, 246, 0.35)");
    gradient.addColorStop(1, "rgba(59, 130, 246, 0.01)");

    equityChartInstance = new Chart(ctx, {
        type: "line",
        data: {
            labels: labels,
            datasets: [{
                label: "Portfolio Value (USD)",
                data: dataPoints,
                borderColor: "#00f2fe",
                borderWidth: 3,
                pointBackgroundColor: "#3b82f6",
                pointBorderColor: "rgba(255, 255, 255, 0.8)",
                pointHoverRadius: 6,
                fill: true,
                backgroundColor: gradient,
                tension: 0.35
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    display: false
                },
                tooltip: {
                    backgroundColor: "#0f172a",
                    titleColor: "#94a3b8",
                    bodyColor: "#f8fafc",
                    borderColor: "rgba(255, 255, 255, 0.08)",
                    borderWidth: 1,
                    displayColors: false,
                    callbacks: {
                        label: function(context) {
                            return `Portfolio Equity: $${context.raw.toFixed(2)}`;
                        }
                    }
                }
            },
            scales: {
                x: {
                    grid: {
                        color: "rgba(255, 255, 255, 0.02)"
                    },
                    ticks: {
                        color: "#64748b"
                    }
                },
                y: {
                    grid: {
                        color: "rgba(255, 255, 255, 0.02)"
                    },
                    ticks: {
                        color: "#64748b",
                        callback: function(value) {
                            return "$" + value;
                        }
                    }
                }
            }
        }
    });
}
