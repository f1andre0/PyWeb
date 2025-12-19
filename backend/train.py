# train.py (V7 - Embedding升级版)
import torch
from model import JobRecommenderGNN
import torch.nn.functional as F
import os

# --- 配置 ---
GRAPH_DATA_PATH = 'hetero_data_3.pt'
MODEL_PATH = 'trained_model_3.pt'
HIDDEN_CHANNELS = 128
OUT_CHANNELS = 64

# --- 训练超参数 ---
EPOCHS = 5000
MAX_LR = 0.01
WEIGHT_DECAY = 1e-4


def main():
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"使用设备: {device}")

    if not os.path.exists(GRAPH_DATA_PATH):
        print(f"❌ 错误: 找不到图谱文件 '{GRAPH_DATA_PATH}'。")
        return

    # 加载数据
    try:
        try:
            data = torch.load(GRAPH_DATA_PATH, map_location=device, weights_only=False)
        except TypeError:
            data = torch.load(GRAPH_DATA_PATH, map_location=device)
    except Exception as e:
        print(f"❌ 加载图数据失败: {e}")
        return

    data = data.to(device)
    num_nodes_dict = {
        'job': data['job'].num_nodes,
        'city': data['city'].num_nodes,
        'skill': data['skill'].num_nodes
    }
    print(f"图谱规模: {num_nodes_dict}")

    model = JobRecommenderGNN(
        hidden_channels=HIDDEN_CHANNELS,
        out_channels=OUT_CHANNELS,
        num_nodes_dict=num_nodes_dict
    ).to(device)

    # 优化器
    optimizer = torch.optim.AdamW(model.parameters(), lr=MAX_LR / 10, weight_decay=WEIGHT_DECAY)

    # 调度器
    scheduler = torch.optim.lr_scheduler.OneCycleLR(
        optimizer,
        max_lr=MAX_LR,
        total_steps=EPOCHS,
        pct_start=0.3,
        div_factor=25,
        final_div_factor=1000
    )

    print(f"🚀 开始 Embedding 增强版训练 (Epochs={EPOCHS})...")

    model.train()
    for epoch in range(1, EPOCHS + 1):
        optimizer.zero_grad()

        _, pred_salary = model(data)

        true_salary = data['job'].y
        mask = true_salary > 0

        if mask.sum() == 0:
            print("❌ 警告: 没有有效的薪资数据！")
            break

        loss = F.mse_loss(pred_salary[mask], true_salary[mask])

        loss.backward()
        optimizer.step()
        scheduler.step()

        if epoch % 100 == 0:
            current_lr = optimizer.param_groups[0]['lr']
            print(f'Epoch: {epoch:05d}, Loss: {loss.item():.4f}, LR: {current_lr:.6f}')

    print("✅ 训练完成！")
    torch.save(model.state_dict(), MODEL_PATH)
    print(f"模型已保存至: {MODEL_PATH}")


if __name__ == '__main__':
    main()