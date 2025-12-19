# model.py (V3 - 加入Embedding层)
import torch
import torch.nn.functional as F
from torch_geometric.nn import HeteroConv, SAGEConv


class HeteroGNNEncoder(torch.nn.Module):
    def __init__(self, hidden_channels, out_channels):
        super().__init__()
        # 定义第一层图卷积
        self.conv1 = HeteroConv({
            ('job', 'in_city', 'city'): SAGEConv((-1, -1), hidden_channels),
            ('job', 'requires', 'skill'): SAGEConv((-1, -1), hidden_channels),
            ('city', 'has_job', 'job'): SAGEConv((-1, -1), hidden_channels),
            ('skill', 'is_for', 'job'): SAGEConv((-1, -1), hidden_channels),
        }, aggr='sum')

        # 定义第二层图卷积
        self.conv2 = HeteroConv({
            ('job', 'in_city', 'city'): SAGEConv((-1, -1), out_channels),
            ('job', 'requires', 'skill'): SAGEConv((-1, -1), out_channels),
            ('city', 'has_job', 'job'): SAGEConv((-1, -1), out_channels),
            ('skill', 'is_for', 'job'): SAGEConv((-1, -1), out_channels),
        }, aggr='sum')

    def forward(self, x_dict, edge_index_dict):
        # 第一层 GNN
        x_dict = self.conv1(x_dict, edge_index_dict)
        x_dict = {key: x.relu() for key, x in x_dict.items()}
        # 第二层 GNN
        x_dict = self.conv2(x_dict, edge_index_dict)
        return x_dict


class JobRecommenderGNN(torch.nn.Module):
    def __init__(self, hidden_channels, out_channels, num_nodes_dict):
        super().__init__()

        self.node_emb = torch.nn.ModuleDict()
        for node_type, num_nodes in num_nodes_dict.items():
            self.node_emb[node_type] = torch.nn.Embedding(num_nodes, hidden_channels)

        # 编码器
        self.encoder = HeteroGNNEncoder(hidden_channels, out_channels)

        # 薪资预测头
        self.salary_predictor = torch.nn.Linear(out_channels, 1)

    def forward(self, data):
        # 1. 特征转化：从 ID 到 Embedding
        x_dict = {}
        for node_type, x in data.x_dict.items():
            # x 原本是 [N, 1] 的 ID，先转成整数索引
            indices = x.long().squeeze()
            # 查表得到向量
            x_dict[node_type] = self.node_emb[node_type](indices)

        # 2. 图神经网络提取特征
        node_embeddings = self.encoder(x_dict, data.edge_index_dict)

        # 3. 预测薪资
        job_embeddings = node_embeddings['job']
        predicted_salary = self.salary_predictor(job_embeddings)

        return node_embeddings, predicted_salary