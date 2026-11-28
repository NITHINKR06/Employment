"use client";

import { useEffect, useState, useRef, useCallback } from "react";
import { IoCloudOutline, IoCheckmarkCircle, IoRefreshOutline, IoHourglassOutline } from "react-icons/io5";

const TOTAL_TIME = 63;
const PING_INTERVAL_MS = 4000;

export default function BackendWakeupModal() {
  const [isVisible, setIsVisible] = useState(false);
  const [isAwake, setIsAwake] = useState(false);
  const [secondsLeft, setSecondsLeft] = useState(TOTAL_TIME);
  const [pingStatus, setPingStatus] = useState("Checking backend status...");
  const [isPinging, setIsPinging] = useState(false);

  const timerRef = useRef(null);
  const pollRef = useRef(null);
  const isPingingRef = useRef(false);

  const getHealthUrl = () => {
    const base = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
    return `${base.replace(/\/+$/, "")}/health`;
  };

  const checkHealth = useCallback(async () => {
    if (isPingingRef.current) return;
    isPingingRef.current = true;
    setIsPinging(true);

    try {
      setPingStatus("Pinging backend server...");
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 6000);

      const res = await fetch(getHealthUrl(), {
        method: "GET",
        signal: controller.signal,
        headers: { Accept: "application/json" },
        cache: "no-store",
      });

      clearTimeout(timeoutId);

      if (res.ok) {
        setIsAwake(true);
        setPingStatus("Backend is awake and ready!");
        if (typeof window !== "undefined") {
          sessionStorage.setItem("backend_awake", "true");
        }
        // Small delay so user sees confirmation before fade-out
        setTimeout(() => {
          setIsVisible(false);
        }, 800);
        return true;
      } else {
        setPingStatus("Backend booting up, awaiting healthy response...");
      }
    } catch {
      setPingStatus("Waiting for server to spin up...");
    } finally {
      isPingingRef.current = false;
      setIsPinging(false);
    }
    return false;
  }, []);

  useEffect(() => {
    // If already verified awake in this browser session, avoid blocking
    if (typeof window !== "undefined" && sessionStorage.getItem("backend_awake") === "true") {
      return;
    }

    // Activate the blur overlay immediately
    setIsVisible(true);

    let active = true;

    // Initial check
    checkHealth().then((alreadyAwake) => {
      if (alreadyAwake || !active) return;

      // Start countdown
      timerRef.current = setInterval(() => {
        setSecondsLeft((prev) => {
          if (prev <= 1) {
            // Reached 0 - trigger an explicit check and reset to 63s cycle if still not awake
            checkHealth();
            return TOTAL_TIME;
          }
          return prev - 1;
        });
      }, 1000);

      // Periodic pinging every few seconds so we wake up immediately when Render responds
      pollRef.current = setInterval(() => {
        if (!isAwake) {
          checkHealth();
        }
      }, PING_INTERVAL_MS);
    });

    return () => {
      active = false;
      if (timerRef.current) clearInterval(timerRef.current);
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, [checkHealth, isAwake]);

  // Clean up intervals once awake
  useEffect(() => {
    if (isAwake) {
      if (timerRef.current) clearInterval(timerRef.current);
      if (pollRef.current) clearInterval(pollRef.current);
    }
  }, [isAwake]);

  if (!isVisible) return null;

  const progressPercent = Math.max(0, Math.min(100, Math.round(((TOTAL_TIME - secondsLeft) / TOTAL_TIME) * 100)));

  return (
    <div
      className="fixed inset-0 z-[99999] flex items-center justify-center bg-black/60 backdrop-blur-md p-4 transition-opacity duration-300"
      role="dialog"
      aria-modal="true"
      aria-label="Backend Server Initializing"
    >
      <div className="w-full max-w-md rounded-2xl bg-surface-container-lowest dark:bg-surface-container-high p-6 sm:p-8 shadow-2xl border border-outline-variant text-center transition-transform duration-300">
        {/* Status Icon */}
        <div className="mx-auto mb-5 flex h-20 w-20 items-center justify-center rounded-full bg-primary-container/20 text-primary">
          {isAwake ? (
            <IoCheckmarkCircle className="h-12 w-12 text-primary animate-bounce" />
          ) : (
            <div className="relative flex items-center justify-center">
              <IoCloudOutline className="h-10 w-10 text-primary animate-pulse" />
              <div className="absolute -bottom-1 -right-1 flex h-6 w-6 items-center justify-center rounded-full bg-primary text-on-primary">
                <IoHourglassOutline className="h-3.5 w-3.5 animate-spin" />
              </div>
            </div>
          )}
        </div>

        {/* Title & Description */}
        <h2 className="text-xl sm:text-2xl font-bold font-display text-on-surface">
          {isAwake ? "Backend Connected!" : "Waking Up Backend Server..."}
        </h2>
        <p className="mt-2 text-sm text-on-surface-variant leading-relaxed">
          {isAwake
            ? "Server is ready. Loading the application now."
            : "Free-tier hosting on Render spins down when idle. Please allow a moment for the server to initialize."}
        </p>

        {/* Countdown & Progress */}
        {!isAwake && (
          <div className="mt-6 rounded-xl bg-surface-container-low dark:bg-surface-container p-4 border border-outline-variant/60">
            <div className="flex items-center justify-between text-sm">
              <span className="font-medium text-on-surface-variant">Estimated wake-up time:</span>
              <span className="font-bold text-lg text-primary tabular-nums">
                {secondsLeft}s
              </span>
            </div>

            {/* Progress Bar */}
            <div className="mt-3 h-2 w-full overflow-hidden rounded-full bg-outline-variant/30">
              <div
                className="h-full bg-primary transition-all duration-1000 ease-linear rounded-full"
                style={{ width: `${progressPercent}%` }}
              />
            </div>

            {/* Sub-status label */}
            <div className="mt-3 flex items-center justify-center gap-1.5 text-xs text-on-surface-variant">
              <span className="relative flex h-2 w-2">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-primary opacity-75"></span>
                <span className="relative inline-flex rounded-full h-2 w-2 bg-primary"></span>
              </span>
              <span>{pingStatus}</span>
            </div>
          </div>
        )}

        {/* Manual retry button */}
        {!isAwake && (
          <div className="mt-5 flex justify-center">
            <button
              type="button"
              onClick={() => checkHealth()}
              disabled={isPinging}
              className="inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-semibold text-primary hover:bg-primary-container/20 transition-colors disabled:opacity-50"
            >
              <IoRefreshOutline className={`h-4 w-4 ${isPinging ? "animate-spin" : ""}`} />
              {isPinging ? "Pinging..." : "Retry ping now"}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
