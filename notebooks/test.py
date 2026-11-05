import json
from pathlib import Path

geojson_path = Path("data/raw/2025-09-28/visualisations/neighbourhoods.geojson")

with open(geojson_path, "r", encoding="utf-8") as f:
    geo_data = json.load(f)

print("=" * 50)
print(f"Loại dữ liệu: {geo_data.get('type')}")               
print(f"Tổng số khu vực: {len(geo_data['features'])}")

# 2. Xem chi tiết 3 khu vực đầu tiên
print("\n" + "=" * 50)
print("Mẫu 3 khu vực:")
print("=" * 50)

for i, feature in enumerate(geo_data["features"][:3], 1):
    props = feature.get("properties", {})
    geom = feature.get("geometry", {})
    
    print(f"\n[Khu vực {i}]")
    print(f" - Tên phường (neighbourhood)      : {props.get('neighbourhood')}")
    print(f" - Quận/nhóm (neighbourhood_group): {props.get('neighbourhood_group')}")
    print(f" - Dạng hình học (Geometry Type)  : {geom.get('type')}")
    
    # Xem tọa độ của ranh giới
    coords = geom.get("coordinates", [])
    if coords and len(coords[0]) > 0:
        sample_points = coords[0][0][:2]
        print(f" - Tọa độ mẫu [Kinh độ, Vĩ độ]    : {sample_points}")