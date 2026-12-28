use std::fs::File;
use std::io::{BufWriter, Write};
use std::path::Path;

use anyhow::Result;
use jni::sys::{JNIEnv, jint, jobject, jstring};

use crate::audio_utils::{decode_mono, pcm_bytes_to_silk, resample_to};
use crate::utils::with_jstring;

const VOICE_RATE: u32 = 24_000;
const FRAME_SAMPLES: usize = 480; // WeKite pads the last SILK frame to 20 ms.

fn encode_video(input: &str, directory: &Path) -> Result<i32> {
    let mut total_ms = 0i32;
    let mut index = 0;
    let mut write_part = |samples: &[i16], rate: u32| -> Result<()> {
        let pcm = resample_to(samples, rate, VOICE_RATE);
        if pcm.is_empty() {
            return Ok(());
        }
        let mut out = BufWriter::new(File::create(directory.join(format!("{index}.silk")))?);
        pcm_bytes_to_silk(&pcm, &mut out)?;
        out.flush()?;
        total_ms += pcm.len().div_ceil(FRAME_SAMPLES) as i32 * 20;
        index += 1;
        Ok(())
    };

    let (tail, rate) = decode_mono(input, true, |samples, rate| {
        let limit = rate as usize * 60;
        while samples.len() >= limit {
            write_part(&samples[..limit], rate)?;
            samples.drain(..limit).for_each(drop);
        }
        Ok(())
    })?;
    if !tail.is_empty() {
        write_part(&tail, rate)?;
    }
    Ok(total_ms)
}

#[unsafe(no_mangle)]
pub extern "C" fn Java_com_github_wekite_features_items_chat_VideoToVoice_encodeVideo(
    env: *mut JNIEnv,
    _this: jobject,
    input: jstring,
    directory: jstring,
) -> jint {
    with_jstring(env, input, |src| {
        with_jstring(env, directory, |dst| {
            encode_video(src, Path::new(dst)).unwrap_or_else(|err| {
                crate::loge!("VideoToVoice: {err}");
                0
            })
        })
    })
    .flatten()
    .unwrap_or(0)
}
