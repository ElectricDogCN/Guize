const messages = {
  idle: "",
  loading: "正在加载",
  queued: "正在准备播放",
  ready: "可以播放",
  unavailable: "暂时无法播放",
};

const id = /^[a-z]{2,12}_[A-Za-z0-9_-]{1,64}$/;
const taskId = /^tsk_[A-Za-z0-9_-]{1,64}$/;
const mediaPath = /^\/media\/v1\/[A-Za-z0-9/_-]+$/;

export class GuizePlayer extends HTMLElement {
  #status;
  #video;
  #request;

  constructor() {
    super();
    const root = this.attachShadow({ mode: "open" });
    this.#status = this.ownerDocument.createElement("p");
    this.#status.setAttribute("role", "status");
    root.append(this.#status);
  }

  connectedCallback() {
    this.#setState("idle");
  }

  disconnectedCallback() {
    this.close();
  }

  async open(request, transport) {
    this.close();
    if (!this.isConnected) return;
    const controller = new AbortController();
    this.#request = controller;
    const { signal } = controller;
    this.#setState("loading");
    try {
      const response = await transport.createPlan(request, { signal });
      if (signal.aborted) return;
      const { status, body } = response;
      const data = body?.data;
      if (status === 202 && body?.code === "ACCEPTED" &&
          typeof data?.taskId === "string" && taskId.test(data.taskId) &&
          data.statusUrl === `/api/v1/tasks/${data.taskId}`) {
        this.#setState("queued");
        this.dispatchEvent(new CustomEvent("guize-playback-queued", {
          detail: { taskId: data.taskId, statusUrl: data.statusUrl },
        }));
        return;
      }
      const expiresAt = typeof data?.expiresAt === "string" ? Date.parse(data.expiresAt) : NaN;
      if (status !== 201 || body?.code !== "SUCCESS" ||
          !id.test(data?.assetVersionId) || data.assetVersionId !== request.assetVersionId ||
          typeof data.mediaPath !== "string" || data.mediaPath.length > 2048 ||
          !mediaPath.test(data.mediaPath) || !["RANGE", "HLS", "DASH"].includes(data.protocol) ||
          !request.protocols.includes(data.protocol) || !Number.isFinite(expiresAt) || expiresAt <= Date.now()) {
        this.#fail();
        return;
      }
      const video = this.ownerDocument.createElement("video");
      this.#video = video;
      video.controls = true;
      video.playsInline = true;
      video.preload = "auto";
      video.setAttribute("aria-label", "媒体播放器");
      video.addEventListener("loadeddata", () => this.#setState("ready"), { once: true, signal });
      video.addEventListener("error", () => this.#fail(), { once: true, signal });
      this.shadowRoot.prepend(video);
      await transport.attach(video, data, { signal });
    } catch {
      if (!signal.aborted) this.#fail();
    }
  }

  close() {
    this.#request?.abort();
    this.#request = undefined;
    if (this.#video) {
      this.#video.pause();
      this.#video.removeAttribute("src");
      this.#video.srcObject = null;
      this.#video.load();
      this.#video.remove();
      this.#video = undefined;
    }
    this.#setState("idle");
  }

  #setState(state) {
    this.dataset.state = state;
    this.#status.textContent = messages[state];
    this.#status.hidden = state === "idle";
  }

  #fail() {
    this.close();
    this.#setState("unavailable");
  }
}

export function registerGuizePlayer(registry = customElements) {
  if (!registry.get("guize-player")) registry.define("guize-player", GuizePlayer);
}
