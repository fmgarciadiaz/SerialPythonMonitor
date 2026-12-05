"""Pinned BSP contract for the dedicated acquisition tail; no Q access on import."""
import json
from pathlib import Path
import re
import shlex

from monitor.v21.paths import RESOURCE_ROOT as ROOT
BSP_ROOT='/home/arduino/.arduino15/internal/arduino_zephyr_1.1.0_9d917e296ff4622f/'
BSP_FILES=frozenset(BSP_ROOT+suffix for suffix in (
    'firmwares/zephyr-arduino_uno_q_stm32u585xx.config',
    'firmwares/zephyr-arduino_uno_q_stm32u585xx.dts',
    'firmwares/zephyr-arduino_uno_q_stm32u585xx.elf',
    'firmwares/zephyr-arduino_uno_q_stm32u585xx.hex',
    'firmwares/zephyr-arduino_uno_q_stm32u585xx.bin',
    'variants/_ldscripts/memory-static.ld','variants/_ldscripts/memory-check.ld',
    'variants/_ldscripts/build-dynamic.ld','variants/_ldscripts/build-static.ld',
    'variants/arduino_uno_q_stm32u585xx/syms-dynamic.ld',
    'variants/arduino_uno_q_stm32u585xx/syms-static.ld'))


def load_contract():
    contract=json.loads((ROOT/'arduino/v21/unoq.json').read_text()).get('memory_contract',{})
    if (contract.get('schema')!=2 or contract.get('bsp_version')!='1.1.0' or contract.get('begin')!=0x20060000 or
            contract.get('end')!=0x200c0000 or contract.get('kernel_image_end')!=0x200538d0
            or contract.get('storage_end')!=0x200be060
            or set(contract.get('bsp_files',{}))!=BSP_FILES):
        raise ValueError('Falta el contrato de SRAM3 auditado para Zephyr 1.1.0')
    for digest in contract['bsp_files'].values():
        if not re.fullmatch('[0-9a-f]{64}',digest):
            raise ValueError('Hash inválido en el contrato del BSP V21')
    return contract


def verify_output(text,contract):
    observed={}
    for line in text.splitlines():
        digest,path=line.split(maxsplit=1)
        if path in observed:raise RuntimeError('Duplicate BSP hash result')
        observed[path]=digest
    if observed!=contract['bsp_files']:
        raise RuntimeError('El BSP Zephyr 1.1.0 difiere del auditado. Revisar SRAM3 antes de cargar Scope.')
    return observed


def verify_board(board):
    contract=load_contract()
    verify_output(board.shell('sha256sum',*contract['bsp_files'],capture=True).stdout,contract)
    return contract


def verify_runner(serial,runner):
    contract=load_contract()
    command=shlex.join(['sha256sum',*contract['bsp_files']])
    verify_output(runner('-s',serial,'shell',command),contract)
    return contract
