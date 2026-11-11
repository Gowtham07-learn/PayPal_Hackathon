import "@testing-library/jest-dom";

// Polyfill EventSource and ResizeObserver for jsdom tests
class MockEventSource {
  onmessage: ((ev: MessageEvent) => void) | null = null;
  onerror: (() => void) | null = null;
  addEventListener() {}
  close() {}
}

if (typeof window !== "undefined") {
  (window as any).EventSource = MockEventSource;
  (window as any).ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
}
