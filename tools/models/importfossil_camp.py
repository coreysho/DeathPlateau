#!/usr/bin/env python3
"""
Fossil Island part two, `camp`: Bone Voyage's people and papers, the museum camp's people, and what each of the
camp's six building sites looks like before it is built.

importosrs.py, importosrsnpc.py and importosrslocs.py do the work; this only says what to bring. The finished chest,
bench, well, pot, wheel and loom came with the island (importfossilisland.py). What it writes is the start of it and
not the end: the configs were gone over by hand afterwards, so running it again over them would lose that.

  python -I importfossil_camp.py --content ../../work/camp/content
"""
import argparse, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))

ITEMS = ['id:21528=sawmill_proposal', 'id:21529=sawmill_agreement', 'id:21530=bone_charm', 'id:21531=potion_of_sealegs']
MAN = 'ready=human_ready walk=human_walk_f'
OLD = 'ready=osrs:6393 walk=osrs:6395'
QUEST = ['1938 barge_foreman ready=osrs:6458', f'7761 lead_navigator {MAN}', f'7763 junior_navigator {MAN}',
         f'7765 barge_john {OLD}', f'7766 barge_david {OLD}']
CAMP = ['7772 camp_peter ready=osrs:4594', '7791 camp_david ready=osrs:7745', '7790 camp_john ready=osrs:7746', f'7773 camp_charles {OLD}',
        f'7774 camp_archaeologist_john {OLD}', f'7769 camp_shopkeeper {MAN}', '8053 jardric ready=dwarf_ready walk=dwarf_walk']
SITES = {30927: 'fossil_bank_chest_site', 30929: 'fossil_cleaning_bench_site', 30931: 'fossil_well_site',
         30933: 'fossil_cooking_pot_site', 30935: 'fossil_spinning_wheel_site', 30937: 'fossil_loom_site'}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--content', required=True)
    ap.add_argument('--cache', default='C:/LostCityServer/caches/osrs-2746')
    a = ap.parse_args()
    quest = os.path.join(a.content, 'scripts', 'quests', 'quest_bonevoyage')
    camp = os.path.join(a.content, 'scripts', 'areas', 'area_fossil_island')
    os.makedirs(os.path.join(quest, 'configs'), exist_ok=True)
    def run(tool, *args): subprocess.run([sys.executable, '-I', os.path.join(HERE, tool), a.cache, *args, '--content', a.content], check=True)
    def batch(name, rows):
        p = os.path.join(a.content, '..', name); open(p, 'w').write('\n'.join(rows)); return p
    run('importosrs.py', '--batch', batch('camp_items.txt', ITEMS), '--dir', quest, '--out', os.path.join(quest, 'configs', 'quest_bonevoyage.obj'))
    run('importosrsnpc.py', '--batch', batch('camp_quest_npcs.txt', QUEST), '--out', os.path.join(quest, 'configs', 'quest_bonevoyage'))
    run('importosrsnpc.py', '--batch', batch('camp_npcs.txt', CAMP), '--out', os.path.join(camp, 'configs', 'fossil_camp_npcs'))
    args = []
    for i, n in SITES.items(): args += ['--loc', str(i), '--rename', f'{i}:{n}']
    run('importosrslocs.py', *args, '--out', os.path.join(camp, 'configs', 'fossil_camp_sites'))
    for d, start in ((quest, 'quest_bonevoyage'), (camp, 'fossil_camp')):
        for f in os.listdir(os.path.join(d, 'configs')):
            if f.startswith(start):
                p = os.path.join(d, 'configs', f)
                b = open(p, 'rb').read().replace(b'\r\n', b'\n'); open(p, 'wb').write(b.rstrip(b'\n') + b'\n')


if __name__ == '__main__':
    main()
