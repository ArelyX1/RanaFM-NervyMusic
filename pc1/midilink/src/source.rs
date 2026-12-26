//! Fuente de las señales del puente: Mixxx (entrada MIDI) o manual (UDP ctl).
//!
//! Cada mensaje MIDI se clasifica en una *función* (bpm, play, note...) y el
//! [`SourceGate`] decide quien la controla. El toggle se controla por el
//! puerto de control (UDP 9001) con `SOURCE mixxx | manual [lista]`:
//!
//! - `SOURCE mixxx`            -> todo lo controla Mixxx (entrada MIDI).
//! - `SOURCE manual`           -> todo en modo manual (Mixxx se ignora).
//! - `SOURCE manual bpm,play`  -> solo bpm y play en manual; el resto Mixxx.
//!
//! Si no se envía lista -> `all` (todas las funciones).

use std::sync::{
    atomic::{AtomicBool, AtomicU32, Ordering},
    Arc,
};

/// Funciones del puente que cada fuente puede controlar.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Function {
    Deck = 0,
    Beat = 1,
    Bpm = 2,
    Play = 3,
    Vu = 4,
    Note = 5,
    Cc = 6,
    Mtc = 7,
    /// Mensajes arbitrarios que Mixxx no emite: pitch bend, aftertouch,
    /// program change, sysex libre y bytes crudos.
    Midi = 8,
}

pub const ALL_FUNCTIONS: [Function; 9] = [
    Function::Deck,
    Function::Beat,
    Function::Bpm,
    Function::Play,
    Function::Vu,
    Function::Note,
    Function::Cc,
    Function::Mtc,
    Function::Midi,
];

impl Function {
    /// Bit de esta función en la máscara del gate.
    pub fn bit(self) -> u32 {
        1u32 << (self as u32)
    }

    /// Nombre en minúsculas (clave del protocolo `SOURCE` y de la CLI).
    pub fn name(self) -> &'static str {
        match self {
            Function::Deck => "deck",
            Function::Beat => "beat",
            Function::Bpm => "bpm",
            Function::Play => "play",
            Function::Vu => "vu",
            Function::Note => "note",
            Function::Cc => "cc",
            Function::Mtc => "mtc",
            Function::Midi => "midi",
        }
    }

    pub fn parse(name: &str) -> Option<Function> {
        ALL_FUNCTIONS.iter().copied().find(|f| f.name() == name)
    }
}

/// Máscara con todas las funciones ("all").
pub fn all_mask() -> u32 {
    ALL_FUNCTIONS.iter().fold(0, |acc, f| acc | f.bit())
}

/// Parsea `"all"`, `"bpm,play"` o `"bpm play"` a una máscara.
///
/// Cadena vacía -> todas (si no se envía lista, es `all`).
pub fn parse_list(spec: &str) -> Result<u32, String> {
    let t = spec.trim().to_lowercase();
    if t.is_empty() || t == "all" {
        return Ok(all_mask());
    }
    let mut mask = 0u32;
    for token in t.split(|c: char| c == ',' || c.is_whitespace()) {
        if token.is_empty() {
            continue;
        }
        match Function::parse(token) {
            Some(f) => mask |= f.bit(),
            None => {
                let valid = ALL_FUNCTIONS
                    .iter()
                    .map(|f| f.name())
                    .collect::<Vec<_>>()
                    .join(", ");
                return Err(format!("funcion desconocida: '{token}' (validas: {valid}, all)"));
            }
        }
    }
    if mask == 0 {
        return Err("lista de funciones vacia".into());
    }
    Ok(mask)
}

/// Clasifica un mensaje MIDI crudo por la función que representa.
///
/// Es la misma clasificación para la entrada de Mixxx y para los comandos
/// manuales, salvo `NOTE`/`VU`/`CC`... que se clasifican por su comando.
pub fn classify(raw: &[u8]) -> Function {
    match raw.first().map(|b| b & 0xF0) {
        Some(0x80) | Some(0x90) if raw.len() >= 2 => match raw[1] {
            0x30 => Function::Deck,
            0x32 => Function::Beat,
            0x34 | 0x36 | 0x37 => Function::Bpm,
            0x38 => Function::Play,
            0x40..=0x6C => Function::Vu,
            _ => Function::Note,
        },
        Some(0xB0..=0xBF) => Function::Cc,
        // Program change, channel pressure y pitch bend: no los emite Mixxx
        // en este mapping, van al grupo `midi` (emision manual arbitraria).
        Some(0xC0..=0xDF) | Some(0xE0..=0xEF) => Function::Midi,
        // Sysex: el fullframe MTC del mapping es `mtc`; cualquier otro, `midi`.
        Some(0xF0) if raw.starts_with(&[0xF0, 0x7F, 0x7F, 0x01, 0x01]) => Function::Mtc,
        Some(0xF0) => Function::Midi,
        _ => Function::Note,
    }
}

/// Estado compartido: quien controla cada función (Mixxx o manual).
#[derive(Clone)]
pub struct SourceGate {
    manual: Arc<AtomicBool>,
    funcs: Arc<AtomicU32>,
}

impl SourceGate {
    pub fn new(manual: bool, funcs: u32) -> Self {
        Self {
            manual: Arc::new(AtomicBool::new(manual)),
            funcs: Arc::new(AtomicU32::new(funcs)),
        }
    }

    pub fn is_manual(&self) -> bool {
        self.manual.load(Ordering::Relaxed)
    }

    /// ¿Pasa el MIDI de entrada de Mixxx para esta función?
    ///
    /// En modo mixxx pasa todo; en modo manual solo las funciones que
    /// **no** están en la lista manual.
    pub fn mixxx_controls(&self, f: Function) -> bool {
        if !self.is_manual() {
            return true;
        }
        self.funcs.load(Ordering::Relaxed) & f.bit() == 0
    }

    /// ¿Acepta el comando manual para esta función?
    ///
    /// En modo mixxx solo el BPM manual (SETTEMPO) sigue disponible, por
    /// compatibilidad con `general/SETTEMPO.sh`.
    pub fn manual_controls(&self, f: Function) -> bool {
        if !self.is_manual() {
            return f == Function::Bpm;
        }
        self.funcs.load(Ordering::Relaxed) & f.bit() != 0
    }

    pub fn set(&self, manual: bool, funcs: u32) {
        self.manual.store(manual, Ordering::Relaxed);
        self.funcs.store(funcs, Ordering::Relaxed);
    }

    /// Texto del estado: `"mixxx"` | `"manual all"` | `"manual bpm,play"`.
    pub fn describe(&self) -> String {
        if !self.is_manual() {
            return "mixxx".to_string();
        }
        let mask = self.funcs.load(Ordering::Relaxed);
        if mask == 0 || mask == all_mask() {
            return "manual all".to_string();
        }
        let names: Vec<&str> = ALL_FUNCTIONS
            .iter()
            .filter(|f| mask & f.bit() != 0)
            .map(|f| f.name())
            .collect();
        format!("manual {}", names.join(","))
    }
}
