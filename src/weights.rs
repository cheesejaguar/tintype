//! Named f32 tensors loaded from / saved to safetensors.
use anyhow::{anyhow, Result};
use candle_core::{DType, Device, Tensor};
use std::collections::BTreeMap;
use std::path::Path;

#[derive(Default, Clone)]
pub struct Weights(pub BTreeMap<String, (Vec<f32>, Vec<usize>)>);

impl Weights {
    /// Load every tensor, stripping `prefix` from names when present.
    pub fn load(path: impl AsRef<Path>, prefix: &str) -> Result<Self> {
        if std::env::var_os("TINTYPE_DIRECT_WEIGHTS").as_deref() == Some(std::ffi::OsStr::new("1")) {
            return Self::load_buffer(&std::fs::read(path)?, prefix);
        }
        let mut out = BTreeMap::new();
        for (name, t) in candle_core::safetensors::load(path.as_ref(), &Device::Cpu)? {
            let shape = t.dims().to_vec();
            let data = t.to_dtype(DType::F32)?.flatten_all()?.to_vec1::<f32>()?;
            out.insert(name.strip_prefix(prefix).unwrap_or(&name).to_string(), (data, shape));
        }
        Ok(Self(out))
    }

    // Validate the header and tensor ranges with the same safetensors parser.
    // Materialize one f32 vector per parameter without building a second full
    // CPU tensor map. Other dtypes retain Candle's conversion semantics.
    fn load_buffer(bytes: &[u8], prefix: &str) -> Result<Self> {
        let source = candle_core::safetensors::SliceSafetensors::new(bytes)?;
        let mut out = BTreeMap::new();
        for (name, view) in source.tensors() {
            let data = if view.dtype() == DType::F32.into() {
                view.data()
                    .chunks_exact(4)
                    .map(|b| f32::from_le_bytes([b[0], b[1], b[2], b[3]]))
                    .collect()
            } else {
                source.load(&name, &Device::Cpu)?.to_dtype(DType::F32)?.flatten_all()?.to_vec1::<f32>()?
            };
            out.insert(name.strip_prefix(prefix).unwrap_or(&name).to_string(), (data, view.shape().to_vec()));
        }
        Ok(Self(out))
    }

    /// Load a PyTorch checkpoint (`.ckpt` / `.pth`). The pickle is parsed
    /// structurally, never executed. Handles both a bare state dict and one
    /// nested under `state_dict`; `prefix` is stripped from names that have it.
    pub fn load_torch(path: impl AsRef<Path>, prefix: &str) -> Result<Self> {
        let tensors = match candle_core::pickle::read_all_with_key(path.as_ref(), Some("state_dict")) {
            Ok(t) if !t.is_empty() => t,
            _ => candle_core::pickle::read_all(path.as_ref())?,
        };
        let mut out = BTreeMap::new();
        for (name, t) in tensors {
            let shape = t.dims().to_vec();
            let data = t.to_dtype(DType::F32)?.flatten_all()?.to_vec1::<f32>()?;
            out.insert(name.strip_prefix(prefix).unwrap_or(&name).to_string(), (data, shape));
        }
        Ok(Self(out))
    }

    pub fn save(&self, path: impl AsRef<Path>) -> Result<()> {
        let m: std::collections::HashMap<String, Tensor> = self
            .0
            .iter()
            .map(|(k, (d, s))| Ok((k.clone(), Tensor::from_slice(d, s.as_slice(), &Device::Cpu)?)))
            .collect::<Result<_>>()?;
        candle_core::safetensors::save(&m, path.as_ref())?;
        Ok(())
    }

    pub fn get(&self, name: &str) -> Result<&(Vec<f32>, Vec<usize>)> {
        self.0.get(name).ok_or_else(|| anyhow!("missing weight `{name}`"))
    }

    pub fn insert(&mut self, name: &str, data: Vec<f32>, shape: Vec<usize>) {
        self.0.insert(name.to_string(), (data, shape));
    }
}

/// Transpose a row-major `[r, c]` matrix.
pub fn transpose2(d: &[f32], r: usize, c: usize) -> Vec<f32> {
    let mut o = vec![0f32; d.len()];
    for i in 0..r {
        for j in 0..c {
            o[j * r + i] = d[i * c + j];
        }
    }
    o
}

#[test]
fn direct_weight_decode_preserves_shapes_bits_and_conversion() -> Result<()> {
    // Let the serializer create the file. An open NamedTempFile can deny
    // the second write handle on Windows.
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("weights.safetensors");
    let values = [-0.0_f32, 1.25, -0.625, f32::from_bits(1)];
    let tensors = std::collections::HashMap::from([
        ("net.w", Tensor::from_slice(&values, (2, 2), &Device::Cpu)?),
        ("bias", Tensor::from_slice(&[0_u8, 255], 2, &Device::Cpu)?),
    ]);
    candle_core::safetensors::save(&tensors, &path)?;
    let bytes = std::fs::read(&path)?;
    let weights = Weights::load_buffer(&bytes, "net.")?;
    assert_eq!(weights.0.len(), 2);
    let (w, shape) = weights.get("w")?;
    assert_eq!(shape, &[2, 2]);
    assert_eq!(w.iter().map(|x| x.to_bits()).collect::<Vec<_>>(), values.map(f32::to_bits));
    assert_eq!(weights.get("bias")?.0, [0.0, 255.0]);
    assert!(Weights::load_buffer(&bytes[..bytes.len()-1], "").is_err());
    Ok(())
}
