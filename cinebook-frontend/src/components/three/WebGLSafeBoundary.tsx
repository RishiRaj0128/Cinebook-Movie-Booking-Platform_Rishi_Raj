import { Component, type ErrorInfo, type ReactNode } from 'react';

export function isWebGLSupported(): boolean {
  if (typeof window === 'undefined' || typeof document === 'undefined') {
    return false;
  }
  try {
    const canvas = document.createElement('canvas');
    return !!(
      window.WebGLRenderingContext &&
      (canvas.getContext('webgl2') || canvas.getContext('webgl'))
    );
  } catch {
    return false;
  }
}

interface WebGLSafeBoundaryProps {
  children: ReactNode;
  fallback?: ReactNode;
}

interface WebGLSafeBoundaryState {
  hasError: boolean;
}

export class WebGLSafeBoundary extends Component<
  WebGLSafeBoundaryProps,
  WebGLSafeBoundaryState
> {
  constructor(props: WebGLSafeBoundaryProps) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError(): WebGLSafeBoundaryState {
    return { hasError: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.warn('3D WebGL scene fell back to 2D:', error.message, info);
  }

  render() {
    if (this.state.hasError || !isWebGLSupported()) {
      return this.props.fallback ?? null;
    }
    return this.props.children;
  }
}
