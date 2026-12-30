REGIONS = {
    "cn-east-3": "华东-上海一",
    "cn-north-4": "华北-北京四",
    "cn-south-1": "华南-广州",
    "cn-southwest-2": "西南-贵阳一",
}


def is_valid_region(region: str) -> bool:
    return region in REGIONS


def region_api_url(region: str) -> str:
    return f"https://agentsandbox.{region}.myhuaweicloud.com"
