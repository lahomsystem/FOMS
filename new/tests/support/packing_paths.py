"""포장 화면이 싣는 파일마다 옛 주소와 새 주소를 적은 표."""
from __future__ import annotations

from tests.support.area_paths import AreaPaths

#: 공장마다 나눈 창의 스크립트는 새 코드에서 한 파일이라 두 이름이 같은 주소를 가리킨다.
PATHS = AreaPaths(
    area="packing",
    code={},
    patches={},
    files={
        "list_script": ("js/shipment/foms-packing.js", "dist/packing.js"),
        "list_style": ("css/components/foms-packing.css", "dist/packing.css"),
        "factory_script": ("js/shipment/foms-packing-factory.js", "dist/packing-factory.js"),
        "factory_view_script": ("js/shipment/foms-packing-factory-view.js", "dist/packing-factory.js"),
        "factory_style": ("css/components/foms-packing-factory.css", "dist/packing-factory.css"),
    },
)
