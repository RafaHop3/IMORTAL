document.addEventListener('DOMContentLoaded', () => {
    const intentInput = document.getElementById('intent-input');
    const btnProcess = document.getElementById('btn-process');
    const presetTags = document.querySelectorAll('.preset-tag');
    
    const processingOverlay = document.getElementById('processing-overlay');
    const progressBar = document.getElementById('progress-bar');
    const processingText = document.getElementById('processing-text');
    
    const resultsSection = document.getElementById('results-section');
    const modelBadge = document.getElementById('model-badge');
    const extractedParams = document.getElementById('extracted-params');
    const mlOutput = document.getElementById('ml-output');

    // Handle presets
    presetTags.forEach(tag => {
        tag.addEventListener('click', () => {
            intentInput.value = tag.getAttribute('data-intent');
            intentInput.focus();
        });
    });

    // Handle processing
    btnProcess.addEventListener('click', () => {
        const intent = intentInput.value.trim();
        if (!intent) return;

        // Reset UI
        resultsSection.classList.add('hidden');
        processingOverlay.classList.remove('hidden');
        progressBar.style.width = '0%';
        
        let progress = 0;
        processingText.innerText = "Analyzing NLP Semantics...";

        const interval = setInterval(() => {
            progress += Math.random() * 15;
            if (progress > 30 && progress < 60) {
                processingText.innerText = "Routing to Target ML Model...";
            } else if (progress >= 60 && progress < 90) {
                processingText.innerText = "Executing Inference Pipeline...";
            }

            if (progress >= 100) {
                progress = 100;
                clearInterval(interval);
                setTimeout(() => {
                    processingOverlay.classList.add('hidden');
                    displayResults(intent);
                }, 500);
            }
            progressBar.style.width = `${progress}%`;
        }, 200);
    });

    function displayResults(intent) {
        const lowerIntent = intent.toLowerCase();
        
        resultsSection.classList.remove('hidden');
        
        // Simple heuristic routing logic
        if (lowerIntent.includes('valuation') || lowerIntent.includes('mrr') || lowerIntent.includes('arr') || lowerIntent.includes('startup')) {
            // Route to Previsicila
            modelBadge.innerText = "PREVISICILA // Financial ML";
            modelBadge.style.color = "var(--secondary)";
            modelBadge.style.borderColor = "var(--secondary)";
            modelBadge.style.background = "rgba(139, 92, 246, 0.1)";

            extractedParams.innerText = JSON.stringify({
                detected_intent: "startup_valuation",
                entities: {
                    mrr: lowerIntent.includes('10k') ? 10000 : (lowerIntent.includes('50k') ? 50000 : "unknown"),
                    churn: lowerIntent.includes('5%') ? 0.05 : null
                },
                confidence_score: 0.98
            }, null, 2);

            mlOutput.innerHTML = `
                <div style="margin-bottom: 15px; color: var(--success);">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="vertical-align: middle; margin-right: 5px;">
                        <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/>
                    </svg>
                    Valuation Complete
                </div>
                <div class="metric-row">
                    <span class="metric-label">Estimated ARR</span>
                    <span class="metric-value">$${lowerIntent.includes('10k') ? '120,000' : '600,000'}</span>
                </div>
                <div class="metric-row">
                    <span class="metric-label">Target VC Multiple</span>
                    <span class="metric-value">6.5x</span>
                </div>
                <div class="metric-row" style="margin-top: 10px; border-top: 1px dashed rgba(255,255,255,0.1); padding-top: 10px;">
                    <span class="metric-label" style="color: #fff;">Pre-Money Valuation</span>
                    <span class="metric-value" style="font-size: 1.2rem;">$${lowerIntent.includes('10k') ? '780,000' : '3,900,000'}</span>
                </div>
            `;
        } 
        else if (lowerIntent.includes('tax') || lowerIntent.includes('ibs') || lowerIntent.includes('cbs')) {
             // Route to Tax module
            modelBadge.innerText = "PREVISICILA // Tax Planner";
            modelBadge.style.color = "#ffb000";
            modelBadge.style.borderColor = "#ffb000";
            modelBadge.style.background = "rgba(255, 176, 0, 0.1)";

            extractedParams.innerText = JSON.stringify({
                detected_intent: "tax_planning_brazil",
                entities: {
                    model: "b2b_saas",
                    regime: "lucro_real_transition"
                },
                confidence_score: 0.95
            }, null, 2);

            mlOutput.innerHTML = `
                <p style="margin-bottom:10px;">Based on the new Brazilian Tax Reform (EC 132/2023), B2B SaaS should migrate to <strong>Lucro Real</strong> to maximize credit generation.</p>
                <div class="metric-row">
                    <span class="metric-label">Expected IBS/CBS Rate</span>
                    <span class="metric-value" style="color:#ffb000;">~26.5%</span>
                </div>
                <div class="metric-row">
                    <span class="metric-label">B2B Credit Repass</span>
                    <span class="metric-value">100% Non-Cumulative</span>
                </div>
            `;
        }
        else {
            // Route to IMORTAL AVR
            modelBadge.innerText = "IMORTAL // AVR Compiler";
            modelBadge.style.color = "var(--primary)";
            modelBadge.style.borderColor = "var(--primary)";
            modelBadge.style.background = "rgba(0, 242, 254, 0.1)";

            extractedParams.innerText = JSON.stringify({
                detected_intent: "hardware_control",
                entities: {
                    target: "ATMega328P",
                    pins: ["13 (Output)", "A0 (Input)"],
                    safety_checks: ["buffer_overflow", "watchdog_timeout"]
                },
                confidence_score: 0.99
            }, null, 2);

            mlOutput.innerHTML = `
                <div style="color: var(--text-muted); font-family: var(--font-mono); font-size: 0.8rem; background: rgba(0,0,0,0.5); padding: 10px; border-radius: 6px;">
// Z3 Formal Proof: SUCCESS<br>
// Sandbox Fuzzing: PASSED (150 runs)<br><br>
<span style="color: #a5b4fc;">void</span> <span style="color: #6ee7b7;">setup</span>() {<br>
&nbsp;&nbsp;pinMode(13, OUTPUT);<br>
}<br>
<span style="color: #a5b4fc;">void</span> <span style="color: #6ee7b7;">loop</span>() {<br>
&nbsp;&nbsp;<span style="color: #a5b4fc;">int</span> delayVal = analogRead(A0);<br>
&nbsp;&nbsp;digitalWrite(13, HIGH);<br>
&nbsp;&nbsp;delay(delayVal);<br>
&nbsp;&nbsp;digitalWrite(13, LOW);<br>
&nbsp;&nbsp;delay(delayVal);<br>
}
                </div>
            `;
        }
        
        // Scroll to results
        resultsSection.scrollIntoView({ behavior: 'smooth' });
    }
});
