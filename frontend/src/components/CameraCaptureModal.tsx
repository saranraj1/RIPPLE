import React, { useCallback, useEffect, useRef, useState } from "react";
import { Camera, RotateCcw, X } from "lucide-react";

interface Props {
  open: boolean;
  onCapture: (file: File) => void;
  onClose: () => void;
}

export const CameraCaptureModal: React.FC<Props> = ({ open, onCapture, onClose }) => {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const openRef = useRef(open);
  const requestIdRef = useRef(0);
  const [error, setError] = useState<string | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [capturedBlob, setCapturedBlob] = useState<Blob | null>(null);
  const [starting, setStarting] = useState(false);

  useEffect(() => {
    openRef.current = open;
  }, [open]);

  const stopStream = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
  }, []);

  const clearPreview = useCallback(() => {
    setPreviewUrl((prev) => {
      if (prev) URL.revokeObjectURL(prev);
      return null;
    });
    setCapturedBlob(null);
  }, []);

  const startCamera = useCallback(async () => {
    const reqId = ++requestIdRef.current;
    stopStream();
    clearPreview();
    setError(null);
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setError("Camera API is unavailable in this browser. Use Upload menu / label instead.");
      return;
    }
    setStarting(true);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 720 } },
        audio: false,
      });
      if (!openRef.current || reqId !== requestIdRef.current) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play().catch(() => undefined);
      }
    } catch (e) {
      if (!openRef.current || reqId !== requestIdRef.current) return;
      const msg =
        e instanceof DOMException && e.name === "NotAllowedError"
          ? "Camera permission denied. Allow camera access or use Upload menu / label."
          : "Could not start camera. Check device permissions or upload a photo.";
      setError(msg);
      stopStream();
    } finally {
      if (reqId === requestIdRef.current) {
        setStarting(false);
      }
    }
  }, [clearPreview, stopStream]);

  useEffect(() => {
    openRef.current = open;
    if (!open) {
      requestIdRef.current += 1;
      stopStream();
      clearPreview();
      setError(null);
      setStarting(false);
      return;
    }
    void startCamera();
    return () => {
      openRef.current = false;
      requestIdRef.current += 1;
      stopStream();
      clearPreview();
    };
  }, [open, startCamera, stopStream, clearPreview]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  const handleShutter = () => {
    const video = videoRef.current;
    const canvas = canvasRef.current;
    if (!video || !canvas || video.videoWidth === 0 || video.videoHeight === 0) {
      setError("Camera preview is not ready yet. Please wait a moment and try again.");
      return;
    }
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(
      (blob) => {
        if (!openRef.current) return;
        if (!blob) {
          setError("Could not capture image frame. Please try again.");
          return;
        }
        stopStream();
        setCapturedBlob(blob);
        setPreviewUrl(URL.createObjectURL(blob));
      },
      "image/jpeg",
      0.9
    );
  };

  const handleUsePhoto = () => {
    if (!capturedBlob) return;
    const file = new File([capturedBlob], `label_${Date.now()}.jpg`, { type: "image/jpeg" });
    stopStream();
    clearPreview();
    onCapture(file);
    onClose();
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 p-4"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="camera-modal-title"
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-xl rounded-2xl bg-surface p-5 shadow-2xl"
      >
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h2 id="camera-modal-title" className="font-display text-lg font-bold text-ink">
              Snap Nutrition Label or Menu
            </h2>
            <p className="text-xs text-ink-muted">Hold steady with bright lighting. Nothing logs until you confirm.</p>
          </div>
          <button
            type="button"
            aria-label="Close camera"
            onClick={onClose}
            className="flex h-8 w-8 items-center justify-center rounded-md bg-surface-inner text-ink-muted hover:text-ink"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="relative aspect-video w-full overflow-hidden rounded-xl bg-black">
          {previewUrl ? (
            <img src={previewUrl} alt="Captured label preview" className="h-full w-full object-contain" />
          ) : (
            <video ref={videoRef} playsInline muted className="h-full w-full object-cover" />
          )}
          <canvas ref={canvasRef} className="hidden" />
          {starting && !error && !previewUrl && (
            <div className="absolute inset-0 flex items-center justify-center bg-black/50 text-xs text-ink-muted">
              Starting camera…
            </div>
          )}
        </div>

        {error && (
          <p role="alert" className="mt-3 rounded-lg border border-danger/40 bg-danger/10 px-3 py-2 text-xs text-danger">
            {error}
          </p>
        )}

        <div className="mt-4 flex flex-wrap justify-end gap-2">
          {previewUrl ? (
            <>
              <button
                type="button"
                onClick={() => void startCamera()}
                className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg bg-surface-inner px-4 text-xs font-semibold text-ink hover:bg-canvas"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Retake
              </button>
              <button
                type="button"
                onClick={handleUsePhoto}
                className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg bg-ember px-5 text-xs font-semibold text-[#140E05] hover:bg-ember-hover"
              >
                Use photo &amp; scan
              </button>
            </>
          ) : (
            <>
              <button
                type="button"
                onClick={onClose}
                className="min-h-[38px] rounded-lg bg-surface-inner px-4 text-xs font-medium text-ink-muted hover:text-ink"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={starting || Boolean(error)}
                onClick={handleShutter}
                className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg bg-ember px-5 text-xs font-semibold text-[#140E05] hover:bg-ember-hover disabled:opacity-40"
              >
                <Camera className="h-3.5 w-3.5" />
                Capture
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
