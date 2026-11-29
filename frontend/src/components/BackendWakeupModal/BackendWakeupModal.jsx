"use client";

import { useEffect, useState, useRef, useCallback } from "react";
import {
  IoCloudOutline,
  IoCheckmarkCircle,
  IoRefreshOutline,
  IoHourglassOutline,
  IoCloseOutline,
} from "react-icons/io5";

const TOTAL_TIME = 63;
const PING_INTERVAL_MS = 4000;
const FETCH_TIMEOUT_MS = 25000;

export default function BackendWakeupModal() {
  const [isVisible, setIsVisible] = useState(false);
  const [isAwake, setIsAwake] = useState(false);
  const [secondsLeft, setSecondsLeft] = useState(TOTAL_TIME);
  const [pingStatus, setPingStatus] = useState("Checking backend connection...");
  const [isPinging, setIsPinging] = useState(false);
  const [isTestMode, setIsTestMode] = useState(false);

  const timerRef = useRef(null);
  const pollRef = useRef(null);
  const isPingingRef = useRef(false);

  const getHealthUrl = () => {
    const base =
      process.env.NEXT_PUBLIC_API_URL ||
      (typeof window !== "undefined" &&
      window.location.hostname !== "localhost" &&
      window.location.hostname !== "127.0.0.1"
        ? "https://promarket-backend.onrender.com/api/v1"
        : "http://localhost:8000/api/v1");
    return `${base.replace(/\/+$/, "")}/health`;
  };

  const checkHealth = useCallback(async () => {
    if (isPingingRef.current) return false;
    isPingingRef.current = true;
    setIsPinging(true);

    try {
      setPingStatus("Pinging backend server...");
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), FETCH_TIMEOUT_MS);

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
        setTimeout(() => {
          setIsVisible(false);
        }, 1200);
        return true;
      } else {
        setPingStatus("Backend booting up, awaiting healthy response...");
      }
    } catch {
      setPingStatus("Waiting for server to spin up on Render...");
    } finally {
      isPingingRef.current = false;
      setIsPinging(false);
    }
    return false;
  }, []);

  useEffect(() => {
    if (typeof window === "undefined") return;

    const urlParams = new URLSearchParams(window.location.search);
    const testWakeup = urlParams.get("test_wakeup") === "true";

    if (testWakeup) {
      setIsTestMode(true);
      setIsVisible(true);
      setSecondsLeft(TOTAL_TIME);
      setPingStatus("Demo mode: testing 63s wake-up countdown UI");

      timerRef.current = setInterval(() => {
        setSecondsLeft((prev) => {
          if (prev <= 1) {
            setIsAwake(true);
            setPingStatus("Demo complete: server is ready!");
            setTimeout(() => setIsVisible(false), 1500);
            return 0;
          }
          return prev - 1;
        });
      }, 1000);

      return () => {
        if (timerRef.current) clearInterval(timerRef.current);
      };
    }

    // Normal mode: check if already verified in this session
    if (sessionStorage.getItem("backend_awake") === "true") {
      return;
    }

    let active = true;

    // If the backend doesn't respond within 1.2s, display the full blur overlay
    const showTimerId = setTimeout(() => {
      if (active && !isAwake) {
        setIsVisible(true);
      }
    }, 1200);

    // Initial ping
    checkHealth().then((alreadyAwake) => {
      clearTimeout(showTimerId);
      if (alreadyAwake || !active) return;

      // Server is cold/sleeping -> show overlay & start countdown
      setIsVisible(true);

      timerRef.current = setInterval(() => {
        setSecondsLeft((prev) => {
          if (prev <= 1) {
            checkHealth();
            return TOTAL_TIME;
          }
          return prev - 1;
        });
      }, 1000);

      pollRef.current = setInterval(() => {
        if (!isAwake) {
          checkHealth();
        }
      }, PING_INTERVAL_MS);
    });

    return () => {
      active = false;
      clearTimeout(showTimerId);
      if (timerRef.current) clearInterval(timerRef.current);
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, [checkHealth, isAwake]);

  useEffect(() => {
    if (isAwake && !isTestMode) {
      if (timerRef.current) clearInterval(timerRef.current);
      if (pollRef.current) clearInterval(pollRef.current);
    }
  }, [isAwake, isTestMode]);

  if (!isVisible) return null;

  const progressPercent = Math.max(
    0,
    Math.min(100, Math.round(((TOTAL_TIME - secondsLeft) / TOTAL_TIME) * 100))
  );

  return (
    <div
      id="backend-wakeup-overlay"
      className="fixed inset-0 z-[99999] flex items-center justify-center bg-black/65 backdrop-blur-md p-4 transition-all duration-300"
      role="dialog"
      aria-modal="true"
      aria-label="Backend Server Initializing"
    >
      <div className="relative w-full max-w-md rounded-2xl bg-surface-container-lowest dark:bg-surface-container-high p-6 sm:p-8 shadow-2xl border border-outline-variant text-center transition-all duration-300">
        {/* Dismiss button in test mode */}
        {isTestMode && (
          <button
            type="button"
            onClick={() => setIsVisible(false)}
            className="absolute top-4 right-4 p-1 rounded-full text-on-surface-variant hover:bg-surface-container transition-colors"
            aria-label="Close demo"
          >
            <IoCloseOutline className="h-6 w-6" />
          </button>
        )}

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
            : "Free-tier hosting on Render spins down when idle. Please allow a moment for the server to spin up."}
        </p>

        {/* Countdown & Progress */}
        {!isAwake && (
          <div className="mt-6 rounded-xl bg-surface-container-low dark:bg-surface-container p-4 border border-outline-variant/60">
            <div className="flex items-center justify-between text-sm">
              <span className="font-medium text-on-surface-variant">
                Estimated wake-up time:
              </span>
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
        {!isAwake && !isTestMode && (
          <div className="mt-5 flex justify-center">
            <button
              type="button"
              onClick={() => checkHealth()}
              disabled={isPinging}
              className="inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-semibold text-primary hover:bg-primary-container/20 transition-colors disabled:opacity-50"
            >
              <IoRefreshOutline
                className={`h-4 w-4 ${isPinging ? "animate-spin" : ""}`}
              />
              {isPinging ? "Pinging..." : "Retry ping now"}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
