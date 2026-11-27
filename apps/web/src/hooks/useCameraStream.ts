'use client';

import { useState, useEffect, useRef, useCallback } from 'react';

export interface CameraDeviceInfo {
  deviceId: string;
  label: string;
}

export interface UseCameraStreamReturn {
  videoRef: React.RefObject<HTMLVideoElement | null>;
  stream: MediaStream | null;
  isStreaming: boolean;
  isLoading: boolean;
  permissionStatus: 'prompt' | 'granted' | 'denied' | 'unsupported';
  error: string | null;
  devices: CameraDeviceInfo[];
  activeDeviceId: string | null;
  facingMode: 'environment' | 'user';
  startCamera: (deviceId?: string, mode?: 'environment' | 'user') => Promise<void>;
  stopCamera: () => void;
  switchFacingMode: () => Promise<void>;
  switchDevice: (deviceId: string) => Promise<void>;
  captureSnapshot: () => Promise<{ blob: Blob; dataUrl: string; width: number; height: number } | null>;
  // MediaRecorder for turntable video
  isRecording: boolean;
  recordingDuration: number;
  startRecording: () => void;
  stopRecording: () => Promise<Blob | null>;
}

export function useCameraStream(): UseCameraStreamReturn {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const recordedChunksRef = useRef<Blob[]>([]);
  const recordingTimerRef = useRef<NodeJS.Timeout | null>(null);

  const [stream, setStream] = useState<MediaStream | null>(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [permissionStatus, setPermissionStatus] = useState<'prompt' | 'granted' | 'denied' | 'unsupported'>('prompt');
  const [error, setError] = useState<string | null>(null);
  const [devices, setDevices] = useState<CameraDeviceInfo[]>([]);
  const [activeDeviceId, setActiveDeviceId] = useState<string | null>(null);
  const [facingMode, setFacingMode] = useState<'environment' | 'user'>('environment');
  const facingModeRef = useRef<'environment' | 'user'>('environment');
  facingModeRef.current = facingMode;

  const [isRecording, setIsRecording] = useState(false);
  const [recordingDuration, setRecordingDuration] = useState(0);

  // Enumerate cameras
  const refreshDevices = useCallback(async () => {
    if (typeof window === 'undefined' || !navigator.mediaDevices?.enumerateDevices) return;
    try {
      const allDevices = await navigator.mediaDevices.enumerateDevices();
      const videoDevices = allDevices
        .filter((d) => d.kind === 'videoinput')
        .map((d, index) => ({
          deviceId: d.deviceId,
          label: d.label || `Camera ${index + 1}`,
        }));
      setDevices(videoDevices);
    } catch (e) {
      console.warn('Could not enumerate camera devices:', e);
    }
  }, []);

  // Check initial permissions
  useEffect(() => {
    if (typeof window === 'undefined') return;

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setPermissionStatus('unsupported');
      setError('Camera access is not supported by this browser or insecure context (HTTPS required).');
      return;
    }

    if (navigator.permissions && navigator.permissions.query) {
      navigator.permissions
        .query({ name: 'camera' as any })
        .then((status) => {
          if (status.state === 'granted') setPermissionStatus('granted');
          else if (status.state === 'denied') setPermissionStatus('denied');
          else setPermissionStatus('prompt');

          status.onchange = () => {
            if (status.state === 'granted') setPermissionStatus('granted');
            else if (status.state === 'denied') setPermissionStatus('denied');
            else setPermissionStatus('prompt');
          };
        })
        .catch(() => {
          // Fallback if query not allowed for camera
        });
    }
  }, []);

  // Stop camera tracks safely releasing hardware
  const stopCamera = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => {
        track.stop();
      });
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setStream(null);
    setIsStreaming(false);

    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      try {
        mediaRecorderRef.current.stop();
      } catch {}
    }
    if (recordingTimerRef.current) {
      clearInterval(recordingTimerRef.current);
    }
    setIsRecording(false);
  }, []);

  // Start camera stream
  const startCamera = useCallback(
    async (deviceId?: string, mode?: 'environment' | 'user', isRetry: boolean = false) => {
      setIsLoading(true);
      setError(null);
      stopCamera();

      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        setPermissionStatus('unsupported');
        setError('Browser does not support camera API or current origin is not secure (requires HTTPS or localhost).');
        setIsLoading(false);
        return;
      }

      const targetMode = mode || facingModeRef.current;
      const constraints: MediaStreamConstraints = {
        audio: false,
        video: deviceId
          ? { deviceId: { exact: deviceId } }
          : {
              facingMode: { ideal: targetMode },
              width: { ideal: 1920 },
              height: { ideal: 1080 },
            },
      };

      try {
        const mediaStream = await navigator.mediaDevices.getUserMedia(constraints);
        streamRef.current = mediaStream;
        setStream(mediaStream);
        setIsStreaming(true);
        setPermissionStatus('granted');

        if (videoRef.current) {
          videoRef.current.srcObject = mediaStream;
          videoRef.current.onloadedmetadata = () => {
            videoRef.current?.play().catch((e) => console.warn('Video play interrupted:', e));
          };
        }

        const activeTrack = mediaStream.getVideoTracks()[0];
        if (activeTrack) {
          const settings = activeTrack.getSettings();
          if (settings.deviceId) setActiveDeviceId(settings.deviceId);
        }

        await refreshDevices();
      } catch (err: any) {
        console.error('Camera access failed:', err);
        if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
          setPermissionStatus('denied');
          setError('Camera permission was denied. Please click the camera icon in your browser address bar to allow access.');
        } else if (err.name === 'NotFoundError' || err.name === 'DevicesNotFoundError') {
          setError('No camera device detected on this computer or smartphone.');
        } else if (err.name === 'NotReadableError' || err.name === 'TrackStartError') {
          // Hardware/device released race condition: auto-retry once after 700ms
          if (!isRetry) {
            setTimeout(() => {
              startCamera(deviceId, mode, true);
            }, 700);
            return;
          }
          setError('Camera is in use by another application or operating system service.');
        } else {
          setError(err.message || 'Failed to initialize camera.');
        }
      } finally {
        setIsLoading(false);
      }
    },
    [stopCamera, refreshDevices]
  );

  // Switch facing mode (Front <-> Rear)
  const switchFacingMode = useCallback(async () => {
    const nextMode = facingMode === 'environment' ? 'user' : 'environment';
    setFacingMode(nextMode);
    await startCamera(undefined, nextMode);
  }, [facingMode, startCamera]);

  // Switch specific device by ID
  const switchDevice = useCallback(
    async (deviceId: string) => {
      setActiveDeviceId(deviceId);
      await startCamera(deviceId);
    },
    [startCamera]
  );

  // High-Res snapshot capture from live video feed
  const captureSnapshot = useCallback(async () => {
    if (!videoRef.current || !isStreaming) return null;
    const video = videoRef.current;
    const width = video.videoWidth || 1280;
    const height = video.videoHeight || 720;

    const canvas = document.createElement('canvas');
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext('2d');
    if (!ctx) return null;

    ctx.drawImage(video, 0, 0, width, height);

    return new Promise<{ blob: Blob; dataUrl: string; width: number; height: number }>((resolve) => {
      canvas.toBlob(
        (blob) => {
          if (blob) {
            const dataUrl = canvas.toDataURL('image/jpeg', 0.95);
            resolve({ blob, dataUrl, width, height });
          }
        },
        'image/jpeg',
        0.95
      );
    });
  }, [isStreaming]);

  // MediaRecorder: continuous turntable video
  const startRecording = useCallback(() => {
    if (!streamRef.current || !isStreaming) return;
    recordedChunksRef.current = [];
    setRecordingDuration(0);

    const stream = streamRef.current;
    let mimeType = 'video/webm;codecs=vp8,opus';
    if (!MediaRecorder.isTypeSupported(mimeType)) {
      mimeType = MediaRecorder.isTypeSupported('video/webm') ? 'video/webm' : 'video/mp4';
    }

    try {
      const recorder = new MediaRecorder(stream, { mimeType });
      recorder.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) {
          recordedChunksRef.current.push(e.data);
        }
      };

      recorder.start(500); // 500ms time slice
      mediaRecorderRef.current = recorder;
      setIsRecording(true);

      const start = Date.now();
      recordingTimerRef.current = setInterval(() => {
        setRecordingDuration(Math.floor((Date.now() - start) / 1000));
      }, 1000);
    } catch (e: any) {
      console.error('Failed to start MediaRecorder:', e);
      setError('Failed to record video stream.');
    }
  }, [isStreaming]);

  const stopRecording = useCallback(async (): Promise<Blob | null> => {
    if (!mediaRecorderRef.current) return null;
    const recorder = mediaRecorderRef.current;

    return new Promise((resolve) => {
      recorder.onstop = () => {
        if (recordingTimerRef.current) clearInterval(recordingTimerRef.current);
        setIsRecording(false);
        const mimeType = recorder.mimeType || 'video/webm';
        const blob = new Blob(recordedChunksRef.current, { type: mimeType });
        resolve(blob);
      };

      if (recorder.state !== 'inactive') {
        recorder.stop();
      } else {
        resolve(null);
      }
    });
  }, []);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      stopCamera();
    };
  }, [stopCamera]);

  return {
    videoRef,
    stream,
    isStreaming,
    isLoading,
    permissionStatus,
    error,
    devices,
    activeDeviceId,
    facingMode,
    startCamera,
    stopCamera,
    switchFacingMode,
    switchDevice,
    captureSnapshot,
    isRecording,
    recordingDuration,
    startRecording,
    stopRecording,
  };
}
