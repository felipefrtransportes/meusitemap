# -*- coding: utf-8 -*-
"""
Tampa do gancho de reboque traseiro - Porsche Panamera 2011 (OEM 97050580300)
Modelagem para impressão 3D - Blender (bpy + bmesh). Testado no Blender 5.1.

Uso: Blender > aba Scripting > abrir este arquivo > Run Script.
      (ou: blender --background --python tampa_reboque_panamera_97050580300.py)

Sistema de fixação conforme a peça original (vista traseira):
  * 1 aba guia em "L" com furo quadrado (encaixa no pino do para-choque)
  * 1 trava de pressão oposta à aba (clique)
  * 1 haste longa de retenção com ponta em arpão (segura a tampa quando aberta)

Sistema de coordenadas (1 unidade = 1 mm):
  * Face frontal (visível, abaulada) virada para +Z.
  * Face traseira da tampa em Z = 0; as travas crescem para -Z.
  * Aba guia em 270° (-Y), trava em 90° (+Y), haste de retenção em 0° (+X).
"""

import math
import bpy
import bmesh
from mathutils import Matrix

# =====================================================================
# PARÂMETROS (mm)
# =====================================================================
CLEAR_SCENE = True          # apaga todos os objetos da cena antes de gerar
EXPORT_STL = ""             # ex.: "/home/voce/tampa_reboque.stl" ("" = não exporta)
SEG = 128                   # resolução circular

# 1) Corpo principal
CAP_D = 42.0                # diâmetro da tampa
CAP_T = 2.5                 # espessura na borda
CHAMFER = 0.5               # chanfro da borda superior externa
DOME = 1.2                  # elevação convexa no centro da face frontal

# Furo do para-choque / espessura da chapa
HOLE_D = 38.5               # diâmetro do furo no para-choque (referência)
GAP = 3.2                   # vão livre tampa -> dente (espessura do para-choque)
EMBED = 0.3                 # quanto cada peça penetra na tampa (garante a união)

# 2) Aba guia em L com furo quadrado
TAB_ANGLE = 270.0
TAB_W = 7.0                 # largura (tangencial)
TAB_T = 1.5                 # espessura da parede vertical
TAB_R_OUT = HOLE_D / 2 - 0.15   # face externa da parede (folga de 0,15 no furo)
TONGUE_T = 1.2              # espessura da lingueta que vai por trás do para-choque
TONGUE_R_END = 24.5         # até onde a lingueta avança radialmente
SLOT = 2.5                  # lado do furo quadrado
SLOT_R = 22.5               # posição radial do centro do furo

# 3) Trava de pressão (oposta à aba)
LATCH_ANGLE = 90.0
LATCH_W = 6.0               # largura
LATCH_T = 1.6               # espessura da haste flexível
LATCH_H = 8.0               # altura total a partir da face traseira
LATCH_R = HOLE_D / 2        # face externa da haste (Ø 38,5)
TOOTH = 0.8                 # projeção do dente (Ø 38,5 -> Ø 40,1)
TOOTH_FLAT = 0.4            # pequeno patamar no topo do dente
TIP_INSET = 0.3             # recuo da ponta (rampa de entrada)

# 4) Haste de retenção com ponta em arpão
ARM_ANGLE = 0.0
ARM_W = 2.5                 # largura (tangencial)
ARM_T = 1.2                 # espessura (flexível)
ARM_R0 = 14.0               # raio onde a haste nasce na face interna
ARM_DROP = 6.0              # quanto ela desce antes de dobrar (fica atrás do para-choque)
ARM_R_END = 30.0            # comprimento radial até a base do arpão
ARROW_L = 4.0               # comprimento da ponta
ARROW_HALF = 1.6            # meia-altura da ponta (farpas de 1,0 mm para cada lado)

# Opcional: olhal central para fio de segurança (pedido original)
ADD_EYELET = False
EYELET_OD = 5.0
EYELET_ID = 2.5
EYELET_W = 2.0


# =====================================================================
# FUNÇÕES AUXILIARES
# =====================================================================
def setup_scene_mm():
    scene = bpy.context.scene
    us = scene.unit_settings
    us.system = 'METRIC'
    us.scale_length = 0.001          # 1 unidade do Blender = 1 mm
    us.length_unit = 'MILLIMETERS'
    screen = getattr(bpy.context, "screen", None)
    if screen:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                for space in area.spaces:
                    if space.type == 'VIEW_3D':
                        space.clip_start = 0.1
                        space.clip_end = 100000.0
                        space.overlay.grid_scale = 1.0


def clear_scene():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for me in list(bpy.data.meshes):
        if me.users == 0:
            bpy.data.meshes.remove(me)


def object_from_bmesh(bm, name):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def revolve(profile, name, seg=SEG):
    """Sólido de revolução fechado em torno de Z.
    profile: lista (r, z); o primeiro e o último ponto devem ter r = 0 (polos)."""
    bm = bmesh.new()
    p0, p1 = profile[0], profile[-1]
    bottom = bm.verts.new((0.0, 0.0, p0[1]))
    top = bm.verts.new((0.0, 0.0, p1[1]))
    rings = []
    for r, z in profile[1:-1]:
        ring = []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))
        rings.append(ring)
    for i in range(seg):
        j = (i + 1) % seg
        bm.faces.new((bottom, rings[0][j], rings[0][i]))
        for k in range(len(rings) - 1):
            a, b = rings[k], rings[k + 1]
            bm.faces.new((a[i], a[j], b[j], b[i]))
        bm.faces.new((top, rings[-1][i], rings[-1][j]))
    return object_from_bmesh(bm, name)


def radial_prism(profile, width, angle_deg, name):
    """Extrude um polígono do plano (r, z) com 'width' na direção tangencial,
    girado 'angle_deg' em torno de Z."""
    th = math.radians(angle_deg)
    c, s = math.cos(th), math.sin(th)
    bm = bmesh.new()
    sides = []
    for t in (-width / 2, width / 2):
        sides.append([bm.verts.new((r * c - t * s, r * s + t * c, z)) for r, z in profile])
    n = len(profile)
    bm.faces.new(sides[0])
    bm.faces.new(list(reversed(sides[1])))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((sides[0][i], sides[0][j], sides[1][j], sides[1][i]))
    return object_from_bmesh(bm, name)


def box(center, size, angle_deg, name):
    """Caixa com centro (r, t, z) em coordenadas radiais e tamanho (dr, dt, dz)."""
    r0, t0, z0 = center
    dr, dt, dz = size
    prof = [(r0 - dr / 2, z0 - dz / 2), (r0 + dr / 2, z0 - dz / 2),
            (r0 + dr / 2, z0 + dz / 2), (r0 - dr / 2, z0 + dz / 2)]
    return radial_prism(prof, dt, angle_deg, name)


def cylinder_x(radius, length, center, name, seg=48):
    """Cilindro com eixo no X global."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg,
                          radius1=radius, radius2=radius, depth=length)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0),
                     matrix=Matrix.Rotation(math.pi / 2, 3, 'Y'))
    bmesh.ops.translate(bm, verts=bm.verts, vec=center)
    return object_from_bmesh(bm, name)


def boolean(base, other, op):
    mod = base.modifiers.new(name=f"{op}_{other.name}", type='BOOLEAN')
    mod.operation = op
    mod.solver = 'EXACT'
    mod.object = other
    other.hide_set(True)
    other.hide_render = True


def bake_modifiers(ob, name):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    me.name = name
    final = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(final)
    return final


# =====================================================================
# 1) CORPO PRINCIPAL: disco + chanfro + face frontal convexa
# =====================================================================
def build_cap():
    R = CAP_D / 2
    a = R - CHAMFER                       # raio onde começa a calota
    h = DOME
    Rs = (a * a + h * h) / (2 * h)        # raio da esfera da calota
    zc = CAP_T + h - Rs                   # centro da esfera
    prof = [(0.0, 0.0), (R, 0.0), (R, CAP_T - CHAMFER), (a, CAP_T)]
    n = 32
    for i in range(1, n):
        r = a * (1 - i / n)
        prof.append((r, zc + math.sqrt(Rs * Rs - r * r)))
    prof.append((0.0, CAP_T + h))
    return revolve(prof, "Tampa_Corpo")


# =====================================================================
# 2) ABA GUIA EM "L" COM FURO QUADRADO
# =====================================================================
def build_tab():
    r_in = TAB_R_OUT - TAB_T
    z_lo = -GAP - TONGUE_T
    prof = [(r_in, EMBED), (TAB_R_OUT, EMBED), (TAB_R_OUT, -GAP),
            (TONGUE_R_END, -GAP), (TONGUE_R_END, z_lo), (r_in, z_lo)]
    tab = radial_prism(prof, TAB_W, TAB_ANGLE, "Aba_Guia")
    cutter = box((SLOT_R, 0.0, -GAP - TONGUE_T / 2),
                 (SLOT, SLOT, TONGUE_T + 2.0), TAB_ANGLE, "Cut_Furo_Aba")
    return tab, cutter


# =====================================================================
# 3) TRAVA DE PRESSÃO
# =====================================================================
def build_latch():
    Rw, T = LATCH_R, LATCH_T
    prof = [(Rw - T, EMBED), (Rw, EMBED),
            (Rw, -GAP),                               # vão de 3,2 mm até o dente
            (Rw + TOOTH, -GAP),                       # face de retenção (Ø 40,1)
            (Rw + TOOTH, -GAP - TOOTH_FLAT),
            (Rw - TIP_INSET, -LATCH_H),               # rampa de entrada
            (Rw - T, -LATCH_H)]
    return radial_prism(prof, LATCH_W, LATCH_ANGLE, "Trava")


# =====================================================================
# 4) HASTE DE RETENÇÃO COM ARPÃO
# =====================================================================
def build_arm():
    z_top, z_bot = -ARM_DROP, -ARM_DROP - ARM_T
    prof = [(ARM_R0, EMBED), (ARM_R0 + ARM_T, EMBED), (ARM_R0 + ARM_T, z_top),
            (ARM_R_END, z_top), (ARM_R_END, z_bot), (ARM_R0, z_bot)]
    arm = radial_prism(prof, ARM_W, ARM_ANGLE, "Haste")
    zc = (z_top + z_bot) / 2
    base = ARM_R_END - 0.5                    # sobrepõe 0,5 mm na haste
    head = [(base, zc - ARROW_HALF), (ARM_R_END + ARROW_L, zc), (base, zc + ARROW_HALF)]
    arrow = radial_prism(head, ARM_W, ARM_ANGLE, "Arpao")
    return arm, arrow


def build_eyelet():
    zc = -(EYELET_OD / 2 - 0.5)               # encosta e penetra 0,5 mm na tampa
    ring = cylinder_x(EYELET_OD / 2, EYELET_W, (0, 0, zc), "Olhal")
    hole = cylinder_x(EYELET_ID / 2, EYELET_W + 2, (0, 0, zc), "Cut_Olhal")
    return ring, hole


# =====================================================================
# MONTAGEM, LIMPEZA E VERIFICAÇÃO
# =====================================================================
def cleanup_and_check(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    non_manifold = sum(1 for e in bm.edges if not e.is_manifold)
    boundary = sum(1 for e in bm.edges if e.is_boundary)
    volume = bm.calc_volume(signed=True)
    if volume < 0:                            # garante normais para fora
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        volume = -volume
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    xs = [v.co for v in ob.data.vertices]
    dims = [max(c[i] for c in xs) - min(c[i] for c in xs) for i in range(3)]
    print("=" * 60)
    print(f"Objeto: {ob.name}")
    print(f"Vértices: {len(ob.data.vertices)}  Faces: {len(ob.data.polygons)}")
    print(f"Arestas não-manifold: {non_manifold}  Arestas de borda: {boundary}")
    print(f"Volume: {volume:.1f} mm³   Dimensões: "
          f"{dims[0]:.2f} x {dims[1]:.2f} x {dims[2]:.2f} mm")
    print("WATERTIGHT: " + ("SIM" if non_manifold == 0 and boundary == 0 else "NÃO"))
    print("=" * 60)
    return non_manifold == 0 and boundary == 0


def export_stl(ob, path):
    for o in bpy.context.scene.objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    if hasattr(bpy.ops.wm, "stl_export"):          # Blender 4.1+
        bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True,
                              global_scale=1.0, apply_modifiers=True)
    else:                                          # Blender 3.x / 4.0
        bpy.ops.export_mesh.stl(filepath=path, use_selection=True, global_scale=1.0)
    print(f"STL exportado: {path}")


def main():
    if CLEAR_SCENE:
        clear_scene()
    setup_scene_mm()

    body = build_cap()
    tab, slot_cut = build_tab()
    latch = build_latch()
    arm, arrow = build_arm()
    helpers = [tab, slot_cut, latch, arm, arrow]

    for part in (tab, latch, arm, arrow):
        boolean(body, part, 'UNION')
    boolean(body, slot_cut, 'DIFFERENCE')
    if ADD_EYELET:
        ring, hole = build_eyelet()
        boolean(body, ring, 'UNION')
        boolean(body, hole, 'DIFFERENCE')
        helpers += [ring, hole]

    final = bake_modifiers(body, "Tampa_Reboque_97050580300")
    for o in helpers + [body]:
        bpy.data.objects.remove(o, do_unlink=True)
    for me in list(bpy.data.meshes):
        if me.users == 0:
            bpy.data.meshes.remove(me)

    cleanup_and_check(final)
    for o in bpy.context.scene.objects:
        o.select_set(False)
    final.select_set(True)
    bpy.context.view_layer.objects.active = final

    if EXPORT_STL:
        export_stl(final, bpy.path.abspath(EXPORT_STL))


if __name__ == "__main__":
    main()
