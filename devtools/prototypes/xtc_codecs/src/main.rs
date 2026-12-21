//! Compare candidate XTC decoders without linking the MolSysMT extension.

use std::env;
use std::error::Error;
use std::fs::File;
use std::io::{self, BufReader, BufWriter, Seek, SeekFrom, Write};
use std::time::Instant;

use molly::{selection::AtomSelection, XTCReader, XTCWriter};
use xdrfile::{Trajectory, XTCTrajectory};

type Result<T> = std::result::Result<T, Box<dyn Error>>;

enum Decoder {
    Molly(XTCReader<BufReader<File>>, molly::Frame, Vec<u8>),
    Xdrfile(XTCTrajectory, xdrfile::Frame),
}

struct FrameView<'a> {
    step: i32,
    time: f32,
    precision: f32,
    cell: &'a [f32],
    positions: &'a [f32],
}

impl Decoder {
    fn open(backend: &str, filename: &str, n_atoms: usize) -> Result<Self> {
        match backend {
            "molly" => Ok(Self::Molly(
                XTCReader::new(BufReader::new(File::open(filename)?)),
                molly::Frame::default(),
                Vec::new(),
            )),
            "xdrfile" => Ok(Self::Xdrfile(
                XTCTrajectory::open_read(filename)?,
                xdrfile::Frame::with_len(n_atoms),
            )),
            _ => Err(format!("Unknown decoder: {backend}").into()),
        }
    }

    fn read(&mut self, offset: Option<u64>) -> Result<FrameView<'_>> {
        match self {
            Self::Molly(reader, frame, scratch) => {
                if let Some(offset) = offset {
                    reader.file.seek(SeekFrom::Start(offset))?;
                }
                reader.read_frame_with_scratch(frame, scratch, &AtomSelection::All)?;
                Ok(FrameView {
                    step: frame.step as i32,
                    time: frame.time,
                    precision: frame.precision,
                    cell: &frame.boxvec,
                    positions: &frame.positions,
                })
            }
            Self::Xdrfile(reader, frame) => {
                if let Some(offset) = offset {
                    reader.seek(SeekFrom::Start(offset))?;
                }
                reader.read(frame)?;
                Ok(FrameView {
                    step: i32::try_from(frame.step)?,
                    time: frame.time,
                    precision: f32::NAN,
                    cell: frame.box_vector.as_flattened(),
                    positions: frame.coords.as_flattened(),
                })
            }
        }
    }
}

fn rewrite_first_frame(backend: &str, input: &str, output: &str, atoms: usize) -> Result<()> {
    match Decoder::open(backend, input, atoms)? {
        Decoder::Molly(mut reader, mut frame, _) => {
            reader.read_frame(&mut frame)?;
            XTCWriter::create(output)?.write_frame(&frame)?;
        }
        Decoder::Xdrfile(mut reader, mut frame) => {
            reader.read(&mut frame)?;
            let mut writer = XTCTrajectory::open_write(output)?;
            writer.write(&frame)?;
            writer.flush()?;
        }
    }
    Ok(())
}

fn main() -> Result<()> {
    let args: Vec<String> = env::args().collect();
    let [_, backend, filename, atoms, mode, selection] = &args[..] else {
        return Err(
            "Usage: xtc-codecs BACKEND FILE N_ATOMS seq|seek|dump|rewrite SELECTION_OR_OUTPUT"
                .into(),
        );
    };
    let atoms: usize = atoms.parse()?;
    if mode == "rewrite" {
        return rewrite_first_frame(backend, filename, selection, atoms);
    }
    let requests = match mode.as_str() {
        "seq" => vec![None; selection.parse()?],
        "seek" | "dump" => selection
            .split(',')
            .map(|value| value.parse().map(Some))
            .collect::<std::result::Result<Vec<_>, _>>()?,
        _ => return Err(format!("Unknown mode: {mode}").into()),
    };
    let mut decoder = Decoder::open(backend, filename, atoms)?;
    let mut output = BufWriter::new(io::stdout().lock());
    let mut checksum = 0.0;
    let start = Instant::now();
    for offset in &requests {
        let frame = decoder.read(*offset)?;
        if frame.positions.len() != 3 * atoms {
            return Err("Unexpected XTC atom count".into());
        }
        if mode == "dump" {
            output.write_all(&frame.step.to_le_bytes())?;
            for value in [frame.time, frame.precision]
                .iter()
                .chain(frame.cell)
                .chain(frame.positions)
            {
                output.write_all(&value.to_le_bytes())?;
            }
        } else {
            checksum += f64::from(frame.positions[0]);
        }
    }
    if mode != "dump" {
        writeln!(
            output,
            "{} {} {:.15}",
            requests.len(),
            start.elapsed().as_secs_f64(),
            checksum
        )?;
    }
    output.flush()?;
    Ok(())
}
