# -*- coding: utf-8 -*-
"""
Gera um projeto 3MF para o Bambu Studio (Bambu Lab A1, PETG) a partir do STL,
com as configurações de impressão e de suporte embutidas no objeto.

Uso: python gerar_projeto_bambu.py tampa_reboque_panamera.stl tampa_reboque_PETG_A1.3mf
Requer: pip install trimesh numpy
"""
import sys
import zipfile
import numpy as np
import trimesh

# Configurações por objeto (Metadata/model_settings.config). Elas valem por
# cima do perfil escolhido no Bambu Studio (impressora / filamento / processo).
SETTINGS = {
    # Qualidade
    "layer_height": "0.16",
    "wall_loops": "4",
    "top_shell_layers": "5",
    "bottom_shell_layers": "5",
    "sparse_infill_density": "100%",
    "sparse_infill_pattern": "zig-zag",
    # Suporte: árvore, só apoiado na mesa, fácil de soltar no PETG
    "enable_support": "1",
    "support_type": "tree(auto)",
    "support_style": "tree_organic",
    "support_on_build_plate_only": "1",     # nenhum galho apoiado na peça
    "support_threshold_angle": "30",
    "support_top_z_distance": "0.32",       # 2 camadas de folga: solta fácil
    "support_bottom_z_distance": "0.32",
    "support_object_xy_distance": "0.6",    # mais longe das laterais
    "support_interface_top_layers": "2",
    "support_interface_bottom_layers": "0",
    "support_interface_spacing": "0.5",     # interface mais aberta = menos colada
    "support_interface_pattern": "rectilinear",
    "support_base_pattern": "default",
    "support_base_pattern_spacing": "2.5",
}

NAME = "Tampa_Reboque_Panamera_97050580300"
BED_CENTER = (128.0, 128.0)                 # mesa da A1: 256 x 256 mm


def main(stl_path, out_path):
    m = trimesh.load(stl_path, force="mesh")
    m.merge_vertices()
    assert m.is_watertight, "malha não está fechada"
    # Frente abaulada para cima (melhor acabamento na face visível);
    # todo suporte fica na parte de trás, que não aparece.
    lo, hi = m.bounds
    m.apply_translation([BED_CENTER[0] - (lo[0] + hi[0]) / 2,
                         BED_CENTER[1] - (lo[1] + hi[1]) / 2, -lo[2]])

    verts = "\n".join(f'     <vertex x="{x:.5f}" y="{y:.5f}" z="{z:.5f}"/>' for x, y, z in m.vertices)
    tris = "\n".join(f'     <triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in m.faces)
    model = f'''<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
 <metadata name="Title">{NAME}</metadata>
 <resources>
  <object id="1" type="model">
   <mesh>
    <vertices>
{verts}
    </vertices>
    <triangles>
{tris}
    </triangles>
   </mesh>
  </object>
 </resources>
 <build>
  <item objectid="1" printable="1"/>
 </build>
</model>
'''
    meta = "\n".join(f'    <metadata key="{k}" value="{v}"/>' for k, v in SETTINGS.items())
    config = f'''<?xml version="1.0" encoding="UTF-8"?>
<config>
  <object id="1">
    <metadata key="name" value="{NAME}"/>
    <metadata key="extruder" value="1"/>
{meta}
    <part id="1" subtype="normal_part">
      <metadata key="name" value="{NAME}"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
      <mesh_stat edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/>
    </part>
  </object>
</config>
'''
    content_types = '''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
 <Default Extension="config" ContentType="text/xml"/>
</Types>
'''
    rels = '''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>
'''
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model)
        z.writestr("Metadata/model_settings.config", config)
    print(f"OK: {out_path}  ({len(m.vertices)} vértices, {len(m.faces)} triângulos, "
          f"{m.extents[0]:.1f} x {m.extents[1]:.1f} x {m.extents[2]:.1f} mm)")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
