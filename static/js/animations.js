/**
 * GAMEZONE TOPUP — Lenis Smooth Scroll + GSAP & ScrollTrigger Word Reveal
 */
(function () {
    "use strict";

    const CONFIG = {
        // Pengaturan Lenis Smooth Scroll
        LENIS_DURATION: 1.15,
        LENIS_WHEEL_MULTIPLIER: 0.95,
        LENIS_TOUCH_MULTIPLIER: 1.4,

        // Pengaturan Animasi Judul GSAP
        REPEAT_ON_SCROLL: true,
        WORD_DURATION: 0.8,
        WORD_STAGGER: 0.08,
        SCROLL_START: "top 90%",
    };

    const TITLE_SELECTORS = [
        "main h1",
        "main h2",
        ".hero-banner h1",
        ".hero-banner h2",
        "[data-reveal='words']",
    ].join(", ");

    const CARD_SELECTORS = [
        ".game-card",
        ".feature-card",
        ".mini-voucher-card",
        ".voucher-card",
    ].join(", ");

    let lenisInstance = null;

    function initLenis() {
        if (typeof window.Lenis === "undefined") {
            console.warn("[GZ Anim] Lenis belum dimuat dari CDN.");
            return null;
        }

        const lenis = new window.Lenis({
            duration: CONFIG.LENIS_DURATION,
            easing: function (t) {
                return Math.min(1, 1.001 - Math.pow(2, -10 * t));
            },
            orientation: "vertical",
            gestureOrientation: "vertical",
            smoothWheel: true,
            wheelMultiplier: CONFIG.LENIS_WHEEL_MULTIPLIER,
            touchMultiplier: CONFIG.LENIS_TOUCH_MULTIPLIER,
            infinite: false,
            prevent: function (node) {
                return Boolean(
                    node.closest(".modal-backdrop.open") ||
                    node.closest("[data-lenis-prevent]") ||
                    node.closest(".table-responsive") ||
                    node.tagName === "TEXTAREA" ||
                    node.tagName === "SELECT"
                );
            },
        });

        if (typeof window.ScrollTrigger !== "undefined") {
            lenis.on("scroll", window.ScrollTrigger.update);
        }

        if (typeof window.gsap !== "undefined") {
            window.gsap.ticker.add(function (time) {
                lenis.raf(time * 1000);
            });
            window.gsap.ticker.lagSmoothing(0);
        } else {
            function raf(time) {
                lenis.raf(time);
                requestAnimationFrame(raf);
            }
            requestAnimationFrame(raf);
        }

        document.querySelectorAll('a[href^="#"]').forEach(function (anchor) {
            anchor.addEventListener("click", function (e) {
                const href = anchor.getAttribute("href");
                if (!href || href === "#") return;
                const target = document.querySelector(href);
                if (!target) return;
                e.preventDefault();
                lenis.scrollTo(target, { offset: -80 });
            });
        });

        window.gzLenis = lenis;
        console.log("[GZ Anim] Lenis Smooth Scroll aktif.");
        return lenis;
    }

    function isGradientTextElement(el) {
        const style = window.getComputedStyle(el);
        const clip = style.webkitBackgroundClip || style.backgroundClip || "";
        return clip === "text";
    }

    function splitElementIntoWords(rootEl) {
        if (!rootEl || rootEl.dataset.gzSplitDone === "1") return [];

        const originalText = rootEl.textContent.trim();
        if (!originalText) return [];

        rootEl.setAttribute("aria-label", originalText);
        rootEl.dataset.gzSplitDone = "1";

        const words = [];

        function walk(node, inheritedGradientClass) {
            if (node.nodeType === Node.TEXT_NODE) {
                const raw = node.nodeValue;
                if (!raw || !raw.trim()) return;

                const frag = document.createDocumentFragment();
                const tokens = raw.split(/(\s+)/);

                tokens.forEach(function (token) {
                    if (!token) return;
                    if (/^\s+$/.test(token)) {
                        frag.appendChild(document.createTextNode(token));
                        return;
                    }

                    const mask = document.createElement("span");
                    mask.className = "gz-word-mask";
                    mask.setAttribute("aria-hidden", "true");

                    const word = document.createElement("span");
                    word.className = inheritedGradientClass
                        ? "gz-word " + inheritedGradientClass
                        : "gz-word";
                    word.textContent = token;

                    mask.appendChild(word);
                    frag.appendChild(mask);
                    words.push(word);
                });

                node.parentNode.replaceChild(frag, node);
                return;
            }

            if (node.nodeType === Node.ELEMENT_NODE) {
                if (node.tagName === "BR" || node.tagName === "SVG" || node.tagName === "BUTTON") {
                    return;
                }

                let nextGradientClass = inheritedGradientClass;
                if (isGradientTextElement(node)) {
                    nextGradientClass = node.className;
                    node.style.background = "none";
                    node.style.webkitTextFillColor = "initial";
                }

                Array.from(node.childNodes).forEach(function (child) {
                    walk(child, nextGradientClass);
                });
            }
        }

        walk(rootEl, "");
        return words;
    }

    function initTitleReveal() {
        const headings = document.querySelectorAll(TITLE_SELECTORS);
        let animatedCount = 0;

        headings.forEach(function (heading) {
            if (
                heading.closest(".modal-backdrop") ||
                heading.closest(".toast-container") ||
                heading.closest("header") ||
                heading.closest("footer") ||
                heading.hasAttribute("data-no-reveal")
            ) {
                return;
            }

            const words = splitElementIntoWords(heading);
            if (!words.length) return;
            animatedCount++;

            const shouldRepeat =
                CONFIG.REPEAT_ON_SCROLL || heading.dataset.revealRepeat === "true";

            gsap.set(words, {
                yPercent: 120,
                opacity: 0,
                rotateZ: 2,
            });

            const rect = heading.getBoundingClientRect();
            const isAboveFold = rect.top >= 0 && rect.top < window.innerHeight * 0.8;

            if (isAboveFold) {
                gsap.to(words, {
                    yPercent: 0,
                    opacity: 1,
                    rotateZ: 0,
                    duration: CONFIG.WORD_DURATION,
                    stagger: CONFIG.WORD_STAGGER,
                    ease: "power3.out",
                    delay: 0.2,
                });
            } else {
                gsap.to(words, {
                    yPercent: 0,
                    opacity: 1,
                    rotateZ: 0,
                    duration: CONFIG.WORD_DURATION,
                    stagger: CONFIG.WORD_STAGGER,
                    ease: "power3.out",
                    scrollTrigger: {
                        trigger: heading,
                        start: CONFIG.SCROLL_START,
                        toggleActions: shouldRepeat
                            ? "play none none reset"
                            : "play none none none",
                        once: !shouldRepeat,
                    },
                });
            }
        });

        console.log("[GZ Anim] GSAP + ScrollTrigger aktif pada " + animatedCount + " judul.");
    }

    function initCardReveal() {
        const cards = gsap.utils.toArray(CARD_SELECTORS).filter(function (el) {
            return !el.closest(".modal-backdrop") && !el.hasAttribute("data-no-reveal");
        });
        if (!cards.length) return;

        gsap.set(cards, { y: 28, opacity: 0 });

        ScrollTrigger.batch(cards, {
            start: "top 92%",
            once: true,
            onEnter: function (batch) {
                gsap.to(batch, {
                    y: 0,
                    opacity: 1,
                    duration: 0.6,
                    stagger: 0.06,
                    ease: "power3.out",
                });
            },
        });
    }

    function boot() {
        const hasGsap =
            typeof window.gsap !== "undefined" && typeof window.ScrollTrigger !== "undefined";

        if (hasGsap) {
            window.gsap.registerPlugin(window.ScrollTrigger);
        }

        lenisInstance = initLenis();

        if (hasGsap) {
            initTitleReveal();
            initCardReveal();

            window.addEventListener("load", function () {
                if (lenisInstance) lenisInstance.resize();
                window.ScrollTrigger.refresh();
            });
        }
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", boot);
    } else {
        boot();
    }
})();