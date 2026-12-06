"""The reveal step (Kaggle, two T4s): RevealLayer (FLUX.1-dev + its LoRA, occlusion-aware layers) cuts each chosen
picture into layers; only layers that reproduce the painting's own pixels pass the fidelity gate (mean colour error
under 0.05 and edge correlation over 0.5 where the matte is solid, phase 1). Saved per scene, for the engine
(spike/multiplane.py): layers/<name>_meta.json (crop, size, kept layer numbers, gate), layers/<name>_bp.png
(backplate) and layers/<name>_a<k>.png (each kept matte). A scene already done is skipped, so a run that meets its
time limit hands over to the next run (a wait, not a failure). Built as a script by pipeline/kernels.py."""

import gc, glob, json, time
subprocess.run("git clone -q --depth 1 https://github.com/360CVGroup/RevealLayer /tmp/rl", shell=True, check=True)
_m = "/tmp/rl/models/custom_model_mmdit.py"; _s = open(_m).read(); assert _s.count("-1e9") == 1
open(_m, "w").write(_s.replace("-1e9", "-6e4")   # their mask fill overflows fp16 (max 65504)
    .replace("hidden_states[:, l0_len:, :] + delta", "hidden_states[:, l0_len:, :] + delta.to(hidden_states.device)"))
_m = "/tmp/rl/models/custom_pipeline.py"; _s = open(_m).read()
_a = 'transparent_decoder = transparent_decoder.to(dtype=image.dtype, device=image.device)'
_b = 'decoded_fg, decoded_alpha = transparent_decoder(latents, [validation_box])'
assert _s.count(_a) == 2 and _s.count(_b) == 1, (_s.count(_a), _s.count(_b))
_s = _s.replace(_a, 'transparent_decoder = transparent_decoder.to(dtype=torch.float32, device=image.device)')   # trained in fp32
_ind = " " * 16
_s = _s.replace(_b, "\n".join([
    'print("NaN check: latents", int(torch.isnan(latents).sum()), "image", int(torch.isnan(image).sum()), flush=True)',
    _ind + 'decoded_fg, decoded_alpha = transparent_decoder(latents.float(), [validation_box])',
    _ind + 'print("NaN check: alpha", int(torch.isnan(decoded_alpha).sum()), "fg", int(torch.isnan(decoded_fg).sum()), flush=True)']))
open(_m, "w").write(_s)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "/tmp/rl/diffusers", "transformers==4.57.1", "huggingface-hub==0.36.0", "mmengine==0.10.7", "peft==0.15.2", "einops"], check=True)
import transformers, diffusers; print("versions", transformers.__version__, diffusers.__version__, flush=True)
sys.path.insert(0, "/tmp/rl")
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
import numpy as np, torch, torch.nn as nn
from PIL import Image
from pipeline import drive as _drive
from pipeline.runner import run as _run
PROMPT = "Decompose the image into foreground and background."
SKIP = {"sky", "cloud", "water_still", "water_flowing", "sea", "light_shaft", "fire", "smoke_source", "steam_source"}

def boxes_for(desc, W, H):
    out = []
    for r in desc.get("regions", []):
        b = r.get("box") or []
        if len(b) != 4 or str(r.get("material", "")).lower() in SKIP:
            continue
        a = (b[2] - b[0]) * (b[3] - b[1])
        if 0.01 <= a <= 0.5:
            out.append((a, r.get("label", ""), [b[0] * W, b[1] * H, b[2] * W, b[3] * H]))
    out.sort(key=lambda x: -x[0])
    return out[:6]

GENERIC = ["person", "animal", "cottage", "building", "lamp", "lantern", "candle", "fire", "furniture", "boat", "tree"]
STUFF = {"sky", "cloud", "water still", "water flowing", "sea", "light shaft", "smoke source", "steam source", "floor", "wall", "stone wall",
         "ground", "waves", "water", "ceiling", "grass", "road", "house"}
LOW = {"fire", "candle", "lantern", "lamp", "person"}   # lights and people: worth keeping at a lower score
def _iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0, min(a[3], b[3]) - max(a[1], b[1])); i = ix * iy
    ar = lambda r: (r[2] - r[0]) * (r[3] - r[1])
    return i / (ar(a) + ar(b) - i + 1e-6), i / (min(ar(a), ar(b)) + 1e-6)
def vocab(desc_labels):
    ws = [l.replace("_", " ").lower() for l in desc_labels]
    return list(dict.fromkeys([w for w in ws if w not in STUFF] + GENERIC))
def pick(dets, W, H, cap=10):
    """dets: [(box xyxy px, score, label)] -> boxes to separate, far to near. A box over 40% of the frame is scenery, not a
    thing; two boxes on one thing (overlap > 60%, or one inside the other unless a person is involved: a figure in front of
    another, a ghost behind a man) keep the stronger."""
    out = []
    for b, s, l in sorted(dets, key=lambda d: -d[1]):
        l = l.lower().strip()
        if s < (0.25 if l in LOW else 0.3) or l in STUFF or (b[2] - b[0]) * (b[3] - b[1]) > (0.8 if "person" in l or "man" in l.split() or "woman" in l.split() else 0.4) * W * H or (b[2] - b[0]) * (b[3] - b[1]) < 0.002 * W * H:
            continue
        dup = False
        for k in out:
            iou, inside = _iou(b, k[0])
            if iou > 0.6 or (inside > 0.85 and "person" not in (l, k[2])):
                dup = True; break
        if not dup:
            out.append((b, s, l))
    out = out[:cap]
    out.sort(key=lambda d: d[0][3])   # far to near: a thing standing lower in the frame is nearer
    return out


def _body(ep, args):
    from pipeline.config import env as _env
    os.environ["HF_TOKEN"] = _env().get("HF_TOKEN", "")
    from huggingface_hub import snapshot_download
    from accelerate import init_empty_weights, load_checkpoint_and_dispatch, infer_auto_device_map
    from diffusers import FluxTransformer2DModel, AutoencoderKL, FlowMatchEulerDiscreteScheduler
    from models.custom_model_mmdit import CustomFluxTransformer2DModel
    from models.custom_pipeline import CustomFluxPipelineCfg
    from models.custom_model_xvae import AutoencoderKLTransformerTraining as CustomVAE
    from models.adapter import HybridRefiner
    import infer as RL
    t0 = time.time()
    print("gpus", torch.cuda.device_count(), [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())], flush=True)
    base = snapshot_download("black-forest-labs/FLUX.1-dev", allow_patterns=["model_index.json", "scheduler/*", "transformer/*", "vae/*",
                             "text_encoder/*", "text_encoder_2/*", "tokenizer/*", "tokenizer_2/*"])
    rl = snapshot_download("qihoo360/RevealLayer")
    print(f"downloaded in {time.time() - t0:.0f}s", flush=True)
    # 1. the prompt never changes: encode it (and the empty negative) once on the CPU, then drop the text encoders
    tp = CustomFluxPipelineCfg.from_pretrained(base, transformer=None, vae=None, torch_dtype=torch.float32)
    cache = {}
    with torch.no_grad():
        for p_ in (PROMPT, ""):
            pe, ppe, tid = tp.encode_prompt(prompt=p_, prompt_2=None, device=torch.device("cpu"), num_images_per_prompt=1, max_sequence_length=512)
            cache[p_] = (pe, ppe, tid)
    sched = tp.scheduler
    del tp; gc.collect()
    print(f"text encoded in {time.time() - t0:.0f}s", flush=True)
    # 2. the 12B transformer, built empty, its RevealLayer parts real, then filled shard by shard across both GPUs
    cfg = dict(FluxTransformer2DModel.load_config(base, subfolder="transformer"))
    for k in [k for k in cfg if k.startswith("_")]:
        cfg.pop(k)
    cfg["max_layer_num"] = 12
    with init_empty_weights():
        tr = CustomFluxTransformer2DModel.from_config(cfg).to(torch.float16)   # empty params fp16: accelerate stores a loaded tensor in its slot's dtype
    ref = HybridRefiner(feature_dim=3072, pixel_dim=16, time_emb_dim=3072, attn_hidden=1024, num_layers=1, patch_size=2)
    print("refiner", ref.load_state_dict(torch.load(f"{rl}/Refiner.pt", map_location="cpu"), strict=False), flush=True)
    tr.refiner = ref.to(torch.float32)   # it computes in its input's dtype; in fp16 its output is NaN (run 9): fed fp32 below
    tr.layer_pe = nn.Parameter(torch.load(f"{rl}/layer_pe.pt", map_location="cpu").to(torch.float16))
    # placed by hand: the refiner is called through forward_feature_attn, which accelerate's hooks never see, so it
    # must sit whole on a GPU; GPU 0 keeps room for the VAE and the attention mask; the last single blocks stream from RAM
    dm = {k: 0 for k in ("layer_pe", "pos_embed", "time_text_embed", "context_embedder", "x_embedder", "norm_out", "proj_out", "refiner")}
    dm.update({f"transformer_blocks.{i}": (0 if i < 11 else 1) for i in range(19)})
    dm.update({f"single_transformer_blocks.{i}": (1 if i < 24 else "cpu") for i in range(38)})
    print("device map:", {v: sum(1 for x in dm.values() if x == v) for v in set(dm.values())}, flush=True)
    # each tensor read on the CPU, made fp16 there, then placed: never a bf16 shard and its fp16 copy on a GPU together
    from safetensors import safe_open
    from accelerate.utils import set_module_tensor_to_device
    from accelerate import dispatch_model
    def devof(n):
        best = max((k for k in dm if k == "" or n == k or n.startswith(k + ".")), key=len)
        return dm[best]
    # the LoRA (r 64, alpha 64: scale 1) merged into each weight on the CPU as it loads; diffusers' own LoRA loader
    # sees accelerate's hooks and turns the whole model into sequential CPU offload
    from safetensors.torch import load_file
    lora = {}
    for k, v in load_file(f"{rl}/pytorch_lora_weights.safetensors").items():
        mod, ab = k.replace("transformer.module.", "").rsplit(".lora_", 1)
        lora.setdefault(mod, {})[ab[0]] = v
    merged = 0
    for f in sorted(glob.glob(f"{base}/transformer/*.safetensors")):
        with safe_open(f, "pt", device="cpu") as sf:
            for k in sf.keys():
                t = sf.get_tensor(k)
                lo = lora.get(k[:-7]) if k.endswith(".weight") else None
                if lo:
                    t = (t.float() + lo["B"].float() @ lo["A"].float()).to(t.dtype); merged += 1
                set_module_tensor_to_device(tr, k, devof(k), value=t.to(torch.float16), dtype=torch.float16)
        gc.collect()
        print("loaded", os.path.basename(f), [round(torch.cuda.memory_allocated(i) / 2**30, 1) for i in range(2)], flush=True)
    print("lora merged into", merged, "of", len(lora), "weights", flush=True)
    assert merged == len(lora)
    left = [n for n, p_ in tr.named_parameters() if p_.device.type == "meta"]
    print("dtypes:", {str(p_.dtype) for p_ in tr.parameters()}, flush=True)
    print("still empty:", left[:6], len(left), flush=True)
    tr = dispatch_model(tr, device_map=dm, main_device="cuda:0")
    tr.layer_pe.data = tr.layer_pe.data.to("cuda:0")   # a bare parameter: the device map only places submodules
    _ffa = tr.refiner.forward_feature_attn
    def _mv(v):
        return (v.to("cuda:0", torch.float32) if v.is_floating_point() else v.to("cuda:0")) if torch.is_tensor(v) else tuple(_mv(x) for x in v) if isinstance(v, tuple) else v
    tr.refiner.forward_feature_attn = lambda **kw: _ffa(**{k: _mv(v) for k, v in kw.items()}).half()
    vae =AutoencoderKL.from_pretrained(base, subfolder="vae", torch_dtype=torch.float32).to("cuda:0")
    vae.enable_slicing()   # one layer image at a time, not all of them at once
    pipe = CustomFluxPipelineCfg(scheduler=sched, vae=vae, text_encoder=None, tokenizer=None, text_encoder_2=None, tokenizer_2=None, transformer=tr)
    dev0 = torch.device("cuda:0")
    type(pipe)._execution_device = property(lambda self: dev0)
    pipe.encode_prompt = lambda prompt=None, **kw: tuple(t.to(dev0, torch.float16) for t in cache[prompt if prompt else ""])
    class _LD:
        def __init__(s, d): s.d = d
        def sample(s, *a, **k): return s.d.sample(*a, **k).half()
        def mode(s, *a, **k): return s.d.mode(*a, **k).half()
    class _EO:
        def __init__(s, o): s.latent_dist = _LD(o.latent_dist)
    _enc, _dec = vae.encode, vae.decode
    vae.encode = lambda x, *a, **k: _EO(_enc(x.float(), *a, **k))
    vae.decode = lambda z, *a, **k: tuple(t.half() for t in _dec(z.float(), *a, **k))
    vit = "/home/jovyan/boomcheng-work-shcdt/zhaoshihao/pretrained_model/vit32/vit_b_32-d86f8d99.pth"   # their decoder's path, hard-coded
    if not os.path.exists(vit):
        os.makedirs(os.path.dirname(vit), exist_ok=True)
        torch.hub.download_url_to_file("https://download.pytorch.org/models/vit_b_32-d86f8d99.pth", vit)
    xv = CustomVAE(); xv.load_state_dict(torch.load(f"{rl}/xvae/transparent_decoder_ckpt.pth", map_location="cpu"), strict=False)
    xv.to(dev0).eval()
    from transformers import AutoProcessor, AutoModelForZeroShotObjectDetection
    gdp = AutoProcessor.from_pretrained("IDEA-Research/grounding-dino-base")
    gdm = AutoModelForZeroShotObjectDetection.from_pretrained("IDEA-Research/grounding-dino-base").to(dev0).eval()
    def detect(img, desc):
        W, H = img.size
        inp = gdp(images=img.convert("RGB"), text=". ".join(vocab([r.get("label", "") for r in desc.get("regions", [])])) + ".", return_tensors="pt").to(dev0)
        with torch.no_grad():
            o = gdm(**inp)
        r = gdp.post_process_grounded_object_detection(o, inp.input_ids, threshold=0.25, text_threshold=0.25, target_sizes=[(H, W)])[0]
        return pick(list(zip(r["boxes"].tolist(), r["scores"].tolist(), r.get("text_labels", r.get("labels")))), W, H)
    print(f"ready in {time.time() - t0:.0f}s; vram {[round(torch.cuda.memory_allocated(i) / 2**30, 1) for i in range(2)]}", flush=True)
    from pipeline import gem as _gem
    plan = json.load(open(ep.path("plan.json"), encoding="utf-8")) if os.path.exists(ep.path("plan.json")) else None
    if plan is None:
        ep.pull("plan.json"); plan = json.load(open(ep.path("plan.json"), encoding="utf-8"))
    ep.pull("images__", "desc__")
    have = set(_drive.ls(ep.fid))
    from torchvision import transforms
    import cv2 as _cv
    tf = transforms.Compose([transforms.Lambda(lambda im: im.convert("RGB")), transforms.ToTensor(), transforms.Normalize([0.5], [0.5])])
    only = set(args.get("scenes") or [])
    done = kept_total = 0
    for s in plan["scenes"]:
        name = f"scene_{s['id']:03d}"
        if (only and name not in only) or f"layers__{name}_meta.json" in have:
            continue
        if time.time() - t0 > LIMIT:                    # Kaggle's session ends at 12 h: the next run takes over
            raise _gem.QuotaWait(time.time() + 60, "reveal: the session's time is spent; the next run goes on")
        ip = ep.path(f"images/{name}.png")
        if not os.path.exists(ip):
            continue
        img = Image.open(ip); W, H = img.size
        dp = ep.path(f"desc/{name}.json")
        desc = json.load(open(dp)) if os.path.exists(dp) else {}
        meta = {"W": W, "H": H, "keep": [], "res": RES}
        try:
            got = detect(img, desc)
            meta["boxes"] = [(l, round(sc, 2), [round(v) for v in b]) for b, sc, l in got]
            print(f"[{name}] boxes", meta["boxes"], flush=True)
            if got:
                (ch, cw), (th, tw), (oy, ox), _ = RL.resize_with_bbox_edge(img, [], resolution=RES)
                meta.update(cw=cw, ch=ch, tw=tw, th=th, ox=ox, oy=oy)
                boxes = RL.filter_and_align_bboxes([b for b, _, _ in got], W, H, cw, ch, ox, oy, tw, th)
                vb = [[0, 0, tw, th], [0, 0, tw, th]] + boxes
                vb = [(RL.adjust_coordinate(r[0], "floor", max_val=tw), RL.adjust_coordinate(r[1], "floor", max_val=th),
                       RL.adjust_coordinate(r[2], "ceil", max_val=tw), RL.adjust_coordinate(r[3], "ceil", max_val=th)) for r in vb][:12]
                rim = RL._transform_image_consistent_crop(img, cw, ch, tw, th, ox, oy)
                full = tf(rim).to(dev0, torch.float16).unsqueeze(0)
                t1 = time.time()
                with torch.no_grad():
                    out, rgba, _, _ = pipe(prompt=PROMPT, full_image=full, validation_box=vb, generator=torch.Generator(device=dev0).manual_seed(43),
                                         height=th, width=tw, num_layers=len(vb), guidance_scale=1.0, true_gs=1.0, num_inference_steps=30,
                                         transparent_decoder=xv)
                meta["secs"] = round(time.time() - t1)
                I_ = np.asarray(rim.convert("RGB")).astype(np.float32)
                lap = lambda x: _cv.Laplacian(_cv.cvtColor(x.astype(np.uint8), _cv.COLOR_RGB2GRAY).astype(np.float32), _cv.CV_32F)
                gate = []
                for k, a in enumerate(rgba[2:], 2):
                    m_ = a[..., 3] > 127
                    if m_.sum() < 500:
                        gate.append([k, "empty"]); continue
                    err = float(np.abs(a[..., :3].astype(np.float32) - I_)[m_].mean() / 255)
                    corr = float(np.corrcoef(lap(a[..., :3])[m_], lap(I_)[m_])[0, 1])
                    ok = err < 0.05 and corr > 0.5
                    gate.append([k, round(err, 3), round(corr, 2), "KEEP" if ok else "drop"])
                    if ok:
                        rel = f"layers/{name}_a{k}.png"
                        _cv.imwrite(ep.path(rel), a[..., 3]); ep.push(rel); meta["keep"].append(k)
                meta["gate"] = gate
                if meta["keep"]:
                    rel = f"layers/{name}_bp.png"
                    _cv.imwrite(ep.path(rel), _cv.cvtColor(np.ascontiguousarray(rgba[1][..., :3]), _cv.COLOR_RGB2BGR)); ep.push(rel)
                print(f"[{name}] gate {gate} kept {meta['keep']} in {meta['secs']}s", flush=True)
        except Exception as e:                          # one scene's failure leaves that scene one plane, nothing more
            import traceback; traceback.print_exc()
            meta.update(keep=[], error=repr(e)[:300])
            torch.cuda.empty_cache()
        ep.save_json(f"layers/{name}_meta.json", meta)
        done += 1; kept_total += len(meta["keep"])
    return {"revealed": done, "cards": kept_total}

RES = 768
LIMIT = 10.5 * 3600
_run("reveal", EP, ARGS, fn=_body)
