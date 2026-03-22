"""文件工具函数"""
import os


def resolve_path(file_path: str) -> str:
    """将相对路径解析为绝对路径（相对于项目根目录）"""
    if os.path.isabs(file_path):
        return file_path
    from ops.config_loader import get_project_root
    return os.path.join(get_project_root(), file_path)


def check_file_exists(file_path: str) -> bool:
    """检查文件是否存在"""
    return os.path.isfile(resolve_path(file_path))
