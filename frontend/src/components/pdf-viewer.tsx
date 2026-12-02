"use client";
import { useEffect, useRef, useState } from "react";
import type { PDFDocumentProxy, RenderTask } from "pdfjs-dist";
import {
  ChevronLeft,
  ChevronRight,
  ZoomIn,
  ZoomOut,
  LoaderCircle,
  ExternalLink,
} from "lucide-react";
import type { AnalysisResponse, Finding } from "@/lib/analysis";
import {
  rotatedBox,
  boundedCanvasDpr,
  visualFindings,
  colorFor,
  wording,
  calloutPositions,
  type Tone,
} from "@/lib/results";

export function PdfViewer({
  file,
  result,
  findings,
  selected,
  onSelect,
  annotations,
  tone,
  page,
  onPageChange,
}: {
  file: File;
  result: AnalysisResponse;
  findings: Finding[];
  selected: string | null;
  onSelect: (id: string) => void;
  annotations: boolean;
  tone: Tone;
  page: number;
  onPageChange: (page: number) => void;
}) {
  const [pdf, setPdf] = useState<PDFDocumentProxy | null>(null);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);
  const [zoom, setZoom] = useState(1);
  const [width, setWidth] = useState(540);
  const [dimensions, setDimensions] = useState({ w: 400, h: 566 });
  const [rendering, setRendering] = useState(true);
  const canvas = useRef<HTMLCanvasElement>(null);
  const host = useRef<HTMLDivElement>(null);
  useEffect(() => {
    let cancelled = false;
    let task:
      ReturnType<(typeof import("pdfjs-dist"))["getDocument"]> | undefined;
    (async () => {
      try {
        const engine = await import("pdfjs-dist");
        if (cancelled) return;
        engine.GlobalWorkerOptions.workerSrc = "/pdf-assets/pdf.worker.min.mjs";
        task = engine.getDocument({
          data: new Uint8Array(await file.arrayBuffer()),
          enableXfa: false,
          maxImageSize: 16_000_000,
          canvasMaxAreaInBytes: 32_000_000,
          verbosity: 0,
          cMapUrl: "/pdf-assets/cmaps/",
          cMapPacked: true,
          standardFontDataUrl: "/pdf-assets/standard_fonts/",
          wasmUrl: "/pdf-assets/wasm/",
        });
        const document = await task.promise;
        if (cancelled) return;
        if (document.numPages !== result.document.page_count)
          throw new Error("Page count mismatch");
        setPdf(document);
        setError("");
      } catch {
        if (!cancelled)
          setError(
            "The original PDF could not be displayed. Your analysis is still available.",
          );
      }
    })();
    return () => {
      cancelled = true;
      void task?.destroy();
    };
  }, [file, reload, result.document.page_count]);
  useEffect(() => {
    if (!host.current) return;
    const observer = new ResizeObserver((entries) =>
      setWidth(entries[0].contentRect.width),
    );
    observer.observe(host.current);
    return () => observer.disconnect();
  }, []);
  useEffect(() => {
    if (!pdf || !canvas.current) return;
    let cancelled = false;
    let task: RenderTask | undefined;
    const element = canvas.current;
    (async () => {
      try {
        setRendering(true);
        const source = await pdf.getPage(page);
        if (cancelled) return;
        const base = source.getViewport({ scale: 1 });
        const gutter = width < 450 ? 92 : 118;
        const scale = Math.max(0.1, (width - gutter - 28) / base.width) * zoom;
        const viewport = source.getViewport({ scale });
        const dpr = boundedCanvasDpr(viewport.width, viewport.height, window.devicePixelRatio || 1);
        element.width = Math.ceil(viewport.width * dpr);
        element.height = Math.ceil(viewport.height * dpr);
        element.style.width = viewport.width + "px";
        element.style.height = viewport.height + "px";
        setDimensions({ w: viewport.width, h: viewport.height });
        task = source.render({
          canvas: element,
          viewport,
          transform: [dpr, 0, 0, dpr, 0, 0],
        });
        await task.promise;
        if (!cancelled) setRendering(false);
      } catch (e) {
        if (
          !cancelled &&
          !(e instanceof Error && e.name === "RenderingCancelledException")
        )
          setError(
            "This PDF page could not be rendered. Try again or open the original.",
          );
      }
    })();
    return () => {
      cancelled = true;
      task?.cancel();
    };
  }, [pdf, page, width, zoom]);
  const visible = visualFindings(findings, page, selected, Math.min(tone === "Constructive" ? 3 : tone === "Brutal" ? 7 : 12, Math.floor(dimensions.h / 100))).sort(
    (a, b) => (a.bounding_box?.y0 ?? 0) - (b.bounding_box?.y0 ?? 0),
  );
  const marks = visible
    .map((f) => ({
      f,
      box: rotatedBox(
        f.bounding_box!,
        result.document.pages[page - 1]?.rotation ?? 0,
      ),
    }))
    .sort((a, b) => a.box.y - b.box.y);
  const ys = calloutPositions(
    marks.map((m) => m.box.y * dimensions.h),
    dimensions.h,
  );
  function openOriginal() {
    const url = URL.createObjectURL(file);
    const link = document.createElement("a");
    link.href = url;
    link.download = file.name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return (
    <section className="pdf-viewer" aria-label="Original resume PDF">
      <div className="viewer-toolbar">
        <span>
          <span className="live-dot" /> ORIGINAL PDF
        </span>
        <div>
          <button
            type="button"
            title="Zoom out"
            aria-label="Zoom out"
            disabled={zoom <= 0.8}
            onClick={() => setZoom((z) => Math.max(0.8, z - 0.2))}
          >
            <ZoomOut size={16} />
          </button>
          <span>{Math.round(zoom * 100)}%</span>
          <button
            type="button"
            aria-label="Zoom in"
            disabled={zoom >= 2}
            onClick={() => setZoom((z) => Math.min(2, z + 0.2))}
          >
            <ZoomIn size={16} />
          </button>
        </div>
      </div>
      <div ref={host} className="pdf-scroll" aria-busy={rendering && !error}>
        {error ? (
          <div className="viewer-error" role="alert">
            <p>{error}</p>
            <button
              type="button"
              onClick={() => {
                setPdf(null);
                setError("");
                setReload((n) => n + 1);
              }}
            >
              Retry PDF view
            </button>
            <button type="button" onClick={openOriginal}>
              Download original <ExternalLink size={14} />
            </button>
          </div>
        ) : (
          <div
            className="paper-stage"
            style={{ width: dimensions.w + 118, height: dimensions.h }}
          >
            <canvas
              ref={canvas}
              aria-label={`Original resume page ${page}`}
              data-testid="pdf-canvas"
            />
            {rendering && (
              <div className="pdf-rendering" role="status">
                <LoaderCircle className="spin" size={18} /> Rendering original
                page…
              </div>
            )}
            {annotations && !rendering && (
              <>
                <svg
                  className="annotation-arrows"
                  width={dimensions.w + 118}
                  height={dimensions.h}
                  aria-hidden="true"
                >
                  {marks.map(({ f, box }, i) => (
                    <g key={f.id} className={`ink-${colorFor(f)}`}>
                      <path
                        d={`M ${dimensions.w + 8} ${ys[i] + 22} Q ${dimensions.w - 4} ${ys[i] + 28}, ${(box.x + box.w) * dimensions.w} ${(box.y + box.h / 2) * dimensions.h}`}
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="1.5"
                        strokeDasharray="4 2"
                      />
                      <circle
                        cx={(box.x + box.w) * dimensions.w}
                        cy={(box.y + box.h / 2) * dimensions.h}
                        r="3"
                        fill="currentColor"
                      />
                    </g>
                  ))}
                </svg>
                {marks.map(({ f, box }, i) => (
                  <div key={f.id}>
                    <button
                      type="button"
                      className={`pdf-highlight ink-${colorFor(f)} ${selected === f.id ? "selected" : ""}`}
                      data-finding-id={f.id}
                      style={{
                        left: box.x * dimensions.w,
                        top: box.y * dimensions.h,
                        width: Math.max(12, box.w * dimensions.w),
                        height: Math.max(14, box.h * dimensions.h),
                      }}
                      aria-label={`Annotation: ${f.title}`}
                      aria-pressed={selected === f.id}
                      onClick={() => onSelect(f.id)}
                    >
                      <span>{i + 1}</span>
                    </button>
                    <button
                      type="button"
                      className={`annotation-note ink-${colorFor(f)} ${selected === f.id ? "selected" : ""}`}
                      style={{ left: dimensions.w + 8, top: ys[i], maxHeight: 76, overflow: "auto", fontStyle: tone === "Constructive" ? "normal" : "italic" }}
                      aria-label={`Open finding: ${f.title}`}
                      onClick={() => onSelect(f.id)}
                    >
                      <b>{String(i + 1).padStart(2, "0")}</b>
                      {wording(f, tone).callout}
                    </button>
                  </div>
                ))}
              </>
            )}
          </div>
        )}
      </div>
      <div className="viewer-pagination">
        <button
          type="button"
          aria-label="Previous PDF page"
          disabled={page === 1}
          onClick={() => onPageChange(page - 1)}
        >
          <ChevronLeft size={16} />
        </button>
        <span>
          Page <strong>{page}</strong> / {result.document.page_count}
        </span>
        <button
          type="button"
          aria-label="Next PDF page"
          disabled={page === result.document.page_count}
          onClick={() => onPageChange(page + 1)}
        >
          <ChevronRight size={16} />
        </button>
      </div>
      <p className="viewer-caption">
        Showing {marks.length} anchored notes on this page. All findings stay in the
        analysis panel.
      </p>
    </section>
  );
}
