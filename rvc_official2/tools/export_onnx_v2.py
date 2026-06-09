import torch
import argparse
from infer.lib.infer_pack.models_onnx import SynthesizerTrnMsNSFsidM

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export RVC model to ONNX format")
    parser.add_argument("--input", required=True, help="Input .pth model path")
    parser.add_argument("--output", default="model.onnx", help="Output ONNX path")
    parser.add_argument("--hidden_channels", type=int, default=256, help="Hidden channels (256 for v1, 768 for v2)")
    args = parser.parse_args()

    ModelPath = args.input
    ExportedPath = args.output
    hidden_channels = args.hidden_channels

    print(f"Loading model: {ModelPath}")
    cpt = torch.load(ModelPath, map_location="cpu", weights_only=True)
    
    # 获取配置
    cpt["config"][-3] = cpt["weight"]["emb_g.weight"].shape[0]  # n_spk
    print(f"Model config: {cpt['config']}")
    
    # 检测模型版本
    if "emb_channels" in cpt.get("config", []):
        version = "v2"
    else:
        version = "v1"
    print(f"Detected model version: {version}")

    # 获取实际的hidden_channels
    hidden_channels = cpt["config"][4]  # 第5个元素是hidden_channels
    print(f"Using hidden_channels: {hidden_channels}")

    # 创建测试输入
    test_phone = torch.rand(1, 200, hidden_channels)  # hidden unit
    test_phone_lengths = torch.tensor([200]).long()  # hidden unit 长度
    test_pitch = torch.randint(size=(1, 200), low=5, high=255)  # 基频
    test_pitchf = torch.rand(1, 200)  # nsf基频
    test_ds = torch.LongTensor([0])  # 说话人ID
    test_rnd = torch.rand(1, 192, 200)  # 噪声

    device = "cpu"

    # 创建模型
    # 从config中提取版本信息（通常是倒数第2或第3个元素）
    version = cpt["config"][-2] if len(cpt["config"]) > 1 else "1"
    print(f"Model version: {version}")
    
    net_g = SynthesizerTrnMsNSFsidM(
        *cpt["config"], version=version, is_half=False
    )
    net_g.load_state_dict(cpt["weight"], strict=False)
    net_g.eval()

    input_names = ["phone", "phone_lengths", "pitch", "pitchf", "ds", "rnd"]
    output_names = ["audio"]

    print(f"Exporting to ONNX...")
    torch.onnx.export(
        net_g,
        (
            test_phone.to(device),
            test_phone_lengths.to(device),
            test_pitch.to(device),
            test_pitchf.to(device),
            test_ds.to(device),
            test_rnd.to(device),
        ),
        ExportedPath,
        dynamic_axes={
            "phone": [1],
            "pitch": [1],
            "pitchf": [1],
            "rnd": [2],
        },
        do_constant_folding=False,
        opset_version=16,
        verbose=False,
        input_names=input_names,
        output_names=output_names,
    )

    print(f"Successfully exported to: {ExportedPath}")
    print("Model ready for ONNX Runtime!")
