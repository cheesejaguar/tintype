//! Thin, typed wrapper over Apple's MPSGraph (Metal Performance Shaders Graph).
//!
//! This is the GPU engine on Apple Silicon: the whole network is compiled into
//! one Metal graph, which is what makes both inference and training fast here.
//! Everything is driven from Rust through `objc2` bindings; there is no C++,
//! Python or shader toolchain involved.
#![cfg(target_os = "macos")]

use std::ffi::c_void;
use std::ptr::NonNull;

use objc2::rc::{autoreleasepool, Retained};
use objc2::runtime::ProtocolObject;
use objc2::AnyThread;
use objc2_foundation::{NSArray, NSData, NSDictionary, NSNumber};
use objc2_metal::{MTLBuffer, MTLCommandQueue, MTLCreateSystemDefaultDevice, MTLDevice, MTLResourceOptions};
use objc2_metal_performance_shaders::MPSDataType;
use objc2_metal_performance_shaders_graph::{
    MPSGraph, MPSGraphCompilationDescriptor, MPSGraphDevice, MPSGraphExecutable, MPSGraphExecutableExecutionDescriptor, MPSGraphOperation,
    MPSGraphShapedType, MPSGraphTensor, MPSGraphTensorData,
};

pub type T = Retained<MPSGraphTensor>;
pub type Op = Retained<MPSGraphOperation>;

/// The command queue every graph of the process runs on. The GPU takes the
/// runs it is given one after another in the order they were handed over,
/// whichever network and thread they come from, so runs handed over without
/// waiting ([`Graph::submit_then`]) follow each other with no gap and never
/// share the GPU, and nothing on the CPU has to take turns.
struct Queue(Retained<ProtocolObject<dyn MTLCommandQueue>>);
// Metal command queues may be used from any thread.
unsafe impl Send for Queue {}
unsafe impl Sync for Queue {}
static QUEUE: std::sync::OnceLock<Option<Queue>> = std::sync::OnceLock::new();

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Precision {
    F32,
    F16,
}

impl Precision {
    fn mps(self) -> MPSDataType {
        match self {
            Precision::F32 => MPSDataType::Float32,
            Precision::F16 => MPSDataType::Float16,
        }
    }
}

pub struct Graph {
    pub g: Retained<MPSGraph>,
    gpu: String,
    mtl: Retained<ProtocolObject<dyn MTLDevice>>,
    dev: Retained<MPSGraphDevice>,
    queue: Retained<ProtocolObject<dyn MTLCommandQueue>>,
    /// Precision used for parameters and activations.
    pub prec: Precision,
}

fn ints(v: &[isize]) -> Retained<NSArray<NSNumber>> {
    let n: Vec<Retained<NSNumber>> = v.iter().map(|&d| NSNumber::new_isize(d)).collect();
    NSArray::from_retained_slice(&n)
}

fn f32_bytes(v: &[f32]) -> &[u8] {
    unsafe { std::slice::from_raw_parts(v.as_ptr() as *const u8, std::mem::size_of_val(v)) }
}

impl Graph {
    pub fn new(prec: Precision) -> anyhow::Result<Self> {
        let mtl = MTLCreateSystemDefaultDevice().ok_or_else(|| anyhow::anyhow!("no Metal device"))?;
        let queue = QUEUE.get_or_init(|| mtl.newCommandQueue().map(Queue)).as_ref().ok_or_else(|| anyhow::anyhow!("no Metal command queue"))?.0.clone();
        let gpu = mtl.name().to_string();
        unsafe { Ok(Self { g: MPSGraph::new(), gpu, dev: MPSGraphDevice::deviceWithMTLDevice(&mtl), mtl, queue, prec }) }
    }

    // ---- leaves -----------------------------------------------------------

    /// Float32 input placeholder (cast to the working precision with [`Graph::cast_in`]).
    pub fn placeholder(&self, shape: &[isize]) -> T {
        unsafe { self.g.placeholderWithShape_dataType_name(Some(&ints(shape)), MPSDataType::Float32, None) }
    }

    /// Input placeholder in the working precision itself: no cast on the
    /// GPU, and half the bytes to hand over in half precision. Feed it with
    /// [`Graph::run_native`].
    pub fn placeholder_native(&self, shape: &[isize]) -> T {
        unsafe { self.g.placeholderWithShape_dataType_name(Some(&ints(shape)), self.prec.mps(), None) }
    }

    fn data_for(&self, data: &[f32]) -> Retained<NSData> {
        match self.prec {
            Precision::F32 => NSData::with_bytes(f32_bytes(data)),
            Precision::F16 => {
                let h: Vec<u16> = data.iter().map(|&x| half::f16::from_f32(x).to_bits()).collect();
                NSData::with_bytes(unsafe { std::slice::from_raw_parts(h.as_ptr() as *const u8, h.len() * 2) })
            }
        }
    }

    /// Frozen parameter.
    pub fn constant(&self, data: &[f32], shape: &[isize]) -> T {
        unsafe { self.g.constantWithData_shape_dataType(&self.data_for(data), &ints(shape), self.prec.mps()) }
    }

    /// Trainable (assignable) parameter.
    pub fn variable(&self, data: &[f32], shape: &[isize]) -> T {
        unsafe { self.g.variableWithData_shape_dataType_name(&self.data_for(data), &ints(shape), self.prec.mps(), None) }
    }

    pub fn scalar(&self, v: f64) -> T {
        unsafe { self.g.constantWithScalar_dataType(v, self.prec.mps()) }
    }

    pub fn cast_in(&self, x: &T) -> T {
        if self.prec == Precision::F32 {
            return x.clone();
        }
        unsafe { self.g.castTensor_toType_name(x, self.prec.mps(), None) }
    }

    pub fn cast_out(&self, x: &T) -> T {
        if self.prec == Precision::F32 {
            return x.clone();
        }
        unsafe { self.g.castTensor_toType_name(x, MPSDataType::Float32, None) }
    }

    // ---- ops --------------------------------------------------------------

    pub fn add(&self, a: &T, b: &T) -> T {
        unsafe { self.g.additionWithPrimaryTensor_secondaryTensor_name(a, b, None) }
    }
    pub fn sub(&self, a: &T, b: &T) -> T {
        unsafe { self.g.subtractionWithPrimaryTensor_secondaryTensor_name(a, b, None) }
    }
    pub fn mul(&self, a: &T, b: &T) -> T {
        unsafe { self.g.multiplicationWithPrimaryTensor_secondaryTensor_name(a, b, None) }
    }
    pub fn div(&self, a: &T, b: &T) -> T {
        unsafe { self.g.divisionWithPrimaryTensor_secondaryTensor_name(a, b, None) }
    }
    pub fn max(&self, a: &T, b: &T) -> T {
        unsafe { self.g.maximumWithPrimaryTensor_secondaryTensor_name(a, b, None) }
    }
    pub fn scale(&self, a: &T, s: f64) -> T {
        self.mul(a, &self.scalar(s))
    }
    pub fn matmul(&self, a: &T, b: &T) -> T {
        unsafe { self.g.matrixMultiplicationWithPrimaryTensor_secondaryTensor_name(a, b, None) }
    }
    pub fn reshape(&self, x: &T, shape: &[isize]) -> T {
        unsafe { self.g.reshapeTensor_withShape_name(x, &ints(shape), None) }
    }
    pub fn transpose(&self, x: &T, a: usize, b: usize) -> T {
        unsafe { self.g.transposeTensor_dimension_withDimension_name(x, a, b, None) }
    }
    pub fn permute(&self, x: &T, perm: &[isize]) -> T {
        unsafe { self.g.transposeTensor_permutation_name(x, &ints(perm), None) }
    }
    pub fn concat(&self, xs: &[T], dim: isize) -> T {
        unsafe { self.g.concatTensors_dimension_name(&NSArray::from_retained_slice(xs), dim, None) }
    }
    pub fn slice(&self, x: &T, dim: usize, start: isize, len: isize) -> T {
        unsafe { self.g.sliceTensor_dimension_start_length_name(x, dim, start, len, None) }
    }
    pub fn softmax(&self, x: &T, axis: isize) -> T {
        unsafe { self.g.softMaxWithTensor_axis_name(x, axis, None) }
    }
    pub fn erf(&self, x: &T) -> T {
        unsafe { self.g.erfWithTensor_name(x, None) }
    }
    pub fn exp(&self, x: &T) -> T {
        unsafe { self.g.exponentWithTensor_name(x, None) }
    }
    pub fn ln(&self, x: &T) -> T {
        unsafe { self.g.logarithmWithTensor_name(x, None) }
    }
    pub fn abs(&self, x: &T) -> T {
        unsafe { self.g.absoluteWithTensor_name(x, None) }
    }
    pub fn sqrt(&self, x: &T) -> T {
        unsafe { self.g.squareRootWithTensor_name(x, None) }
    }
    pub fn square(&self, x: &T) -> T {
        unsafe { self.g.squareWithTensor_name(x, None) }
    }
    pub fn mean(&self, x: &T, axes: &[isize]) -> T {
        unsafe { self.g.meanOfTensor_axes_name(x, &ints(axes), None) }
    }
    pub fn sum(&self, x: &T, axes: &[isize]) -> T {
        unsafe { self.g.reductionSumWithTensor_axes_name(x, Some(&ints(axes)), None) }
    }

    /// Exact (erf) GELU, matching timm / PyTorch `nn.GELU()`.
    pub fn gelu(&self, x: &T) -> T {
        let e = self.erf(&self.scale(x, std::f64::consts::FRAC_1_SQRT_2));
        self.mul(&self.scale(x, 0.5), &self.add(&e, &self.scalar(1.0)))
    }

    /// Layer normalisation over the last axis of a rank-`rank` tensor.
    pub fn layer_norm(&self, x: &T, gamma: &T, beta: &T, eps: f32, rank: isize) -> T {
        let axes = ints(&[rank - 1]);
        unsafe {
            let mean = self.g.meanOfTensor_axes_name(x, &axes, None);
            let var = self.g.varianceOfTensor_axes_name(x, &axes, None);
            self.g.normalizationWithTensor_meanTensor_varianceTensor_gammaTensor_betaTensor_epsilon_name(
                x, &mean, &var, Some(gamma), Some(beta), eps, None,
            )
        }
    }

    // ---- autodiff / state ---------------------------------------------------

    /// d(loss)/d(param) for every parameter, in the same order.
    pub fn gradients(&self, loss: &T, params: &[T]) -> Vec<T> {
        unsafe {
            let d = self.g.gradientForPrimaryTensor_withTensors_name(loss, &NSArray::from_retained_slice(params), None);
            params.iter().map(|p| d.objectForKey(p).expect("missing gradient")).collect()
        }
    }

    pub fn assign(&self, var: &T, value: &T) -> Op {
        unsafe { self.g.assignVariable_withValueOfTensor_name(var, value, None) }
    }

    pub fn read(&self, var: &T) -> T {
        unsafe { self.g.readVariable_name(var, None) }
    }

    // ---- execution ----------------------------------------------------------

    /// Run the graph. `feeds` are `(placeholder, data, shape)`; returns one
    /// `Vec<f32>` per target (targets must be Float32).
    pub fn run(&self, feeds: &[(&T, &[f32], &[isize])], targets: &[T], ops: &[Op]) -> Vec<Vec<f32>> {
        let feeds: Vec<(&T, &[u8], &[isize], MPSDataType)> = feeds.iter().map(|&(t, d, s)| (t, f32_bytes(d), s, MPSDataType::Float32)).collect();
        self.run_typed(&feeds, targets, ops)
    }

    /// Run the graph on one feed whose bytes are already in the working
    /// precision (see [`Graph::placeholder_native`]).
    pub fn run_native(&self, feed: (&T, &[u8], &[isize]), targets: &[T]) -> Vec<Vec<f32>> {
        self.run_typed(&[(feed.0, feed.1, feed.2, self.prec.mps())], targets, &[])
    }

    fn run_typed(&self, feeds: &[(&T, &[u8], &[isize], MPSDataType)], targets: &[T], ops: &[Op]) -> Vec<Vec<f32>> {
        autoreleasepool(|_| unsafe {
            let keys: Vec<&MPSGraphTensor> = feeds.iter().map(|f| &**f.0).collect();
            let vals: Vec<Retained<MPSGraphTensorData>> = feeds
                .iter()
                .map(|(_, data, shape, ty)| {
                    MPSGraphTensorData::initWithDevice_data_shape_dataType(MPSGraphTensorData::alloc(), &self.dev, &NSData::with_bytes(data), &ints(shape), *ty)
                })
                .collect();
            let feeds = NSDictionary::from_retained_objects(&keys, &vals);
            let tgt = NSArray::from_retained_slice(targets);
            let ops_arr = NSArray::from_retained_slice(ops);
            let out = self.g.runWithMTLCommandQueue_feeds_targetTensors_targetOperations(
                &self.queue,
                &feeds,
                &tgt,
                if ops.is_empty() { None } else { Some(&ops_arr) },
            );
            targets
                .iter()
                .map(|t| {
                    let td = out.objectForKey(t).expect("missing target");
                    let n: usize = td.shape().iter().map(|d| d.as_usize()).product();
                    let mut buf = vec![0f32; n];
                    td.mpsndarray().readBytes_strideBytes(
                        NonNull::new(buf.as_mut_ptr() as *mut c_void).unwrap(),
                        std::ptr::null_mut(),
                    );
                    buf
                })
                .collect()
        })
    }

    /// Compile the graph ahead of time for one feed of a fixed shape in the
    /// working precision (see [`Graph::placeholder_native`]) and the given
    /// Float32 targets. Running the result skips the graph's implicit,
    /// per-run lookup and compilation.
    pub fn compile_native(&self, feed: &T, shape: &[isize], targets: &[T]) -> Executable {
        autoreleasepool(|_| unsafe {
            let ty = MPSGraphShapedType::initWithShape_dataType(MPSGraphShapedType::alloc(), Some(&ints(shape)), self.prec.mps());
            let feeds = NSDictionary::from_retained_objects(&[&**feed], &[ty]);
            let tgt = NSArray::from_retained_slice(targets);
            let desc = MPSGraphCompilationDescriptor::new();
            let exe = self.g.compileWithDevice_feeds_targetTensors_targetOperations_compilationDescriptor(Some(&self.dev), &feeds, &tgt, None, Some(&desc));
            Executable { exe, shape: shape.to_vec(), ty: self.prec.mps(), outputs: targets.len(), inputs: Default::default() }
        })
    }

    /// The name of the GPU this graph runs on.
    pub fn gpu_name(&self) -> &str {
        &self.gpu
    }

    /// An input buffer of `exe` holding `data` (bytes in its feed's
    /// precision): one the executable has spare, or a new one. The GPU reads
    /// it directly; it goes back to the executable once its run is over.
    fn input_with(&self, exe: &Executable, data: &[u8]) -> Input {
        let spare = exe.inputs.lock().unwrap_or_else(|e| e.into_inner()).pop();
        let Lent((buf, td)) = spare.unwrap_or_else(|| unsafe {
            let buf = self.mtl.newBufferWithLength_options(data.len(), MTLResourceOptions::StorageModeShared).expect("a GPU input buffer");
            let td = MPSGraphTensorData::initWithMTLBuffer_shape_dataType(MPSGraphTensorData::alloc(), &buf, &ints(&exe.shape), exe.ty);
            Lent((buf, td))
        });
        assert_eq!(buf.length(), data.len(), "feed size for {:?}", exe.shape);
        unsafe { std::ptr::copy_nonoverlapping(data.as_ptr(), buf.contents().as_ptr() as *mut u8, data.len()) };
        Lent((buf, td))
    }

    /// Run a compiled executable on bytes already in its feed's precision,
    /// and wait for its outputs. The bytes are copied once, into a buffer
    /// the GPU reads directly.
    pub fn run_executable(&self, exe: &Executable, data: &[u8]) -> Vec<Vec<f32>> {
        autoreleasepool(|_| unsafe {
            let input = self.input_with(exe, data);
            let inputs = NSArray::from_slice(&[&*(input.0).1]);
            let out = exe.exe.runWithMTLCommandQueue_inputsArray_resultsArray_executionDescriptor(&self.queue, &inputs, None, None);
            let out = (0..exe.outputs).map(|i| read_f32(&out.objectAtIndex(i))).collect();
            exe.inputs.lock().unwrap_or_else(|e| e.into_inner()).push(input);
            out
        })
    }

    /// Hand a run of a compiled executable to the GPU without waiting for
    /// it: the bytes (in its feed's precision) are copied into a buffer of
    /// the run's own, so the caller may reuse them at once, and `done` is
    /// called with the outputs, on a thread of Metal's, when the run is
    /// over. Runs follow each other on the GPU in the order they are handed
    /// over (see [`QUEUE`]); what a run computes does not depend on when it
    /// runs or on what runs around it.
    pub fn submit_then(&self, exe: &Executable, data: &[u8], done: impl FnOnce(Vec<Vec<f32>>) + Send + 'static) {
        autoreleasepool(|_| unsafe {
            let input = self.input_with(exe, data);
            let inputs = NSArray::from_slice(&[&*(input.0).1]);
            let (outputs, spare) = (exe.outputs, exe.inputs.clone());
            // The handler is called once; what it hands back is taken out on that call.
            let after = std::sync::Mutex::new(Some((input, done)));
            let handler: Handler = block2::RcBlock::new(move |results: NonNull<NSArray<MPSGraphTensorData>>, _: *mut objc2_foundation::NSError| {
                let Some((input, done)) = after.lock().unwrap_or_else(|e| e.into_inner()).take() else { return };
                let out = autoreleasepool(|_| (0..outputs).map(|i| read_f32(&results.as_ref().objectAtIndex(i))).collect());
                spare.lock().unwrap_or_else(|e| e.into_inner()).push(input);
                done(out);
            });
            let desc = MPSGraphExecutableExecutionDescriptor::new();
            desc.setCompletionHandler(block2::RcBlock::as_ptr(&handler));
            exe.exe.runAsyncWithMTLCommandQueue_inputsArray_resultsArray_executionDescriptor(&self.queue, &inputs, None, Some(&desc));
        })
    }
}

/// What [`Graph::submit_then`] gives Metal to call when a run is over.
type Handler = block2::RcBlock<dyn Fn(NonNull<NSArray<MPSGraphTensorData>>, *mut objc2_foundation::NSError)>;

/// An input buffer and the tensor data that wraps it.
type Input = Lent<(Buffer, Retained<MPSGraphTensorData>)>;

fn read_f32(td: &MPSGraphTensorData) -> Vec<f32> {
    unsafe {
        let n: usize = td.shape().iter().map(|d| d.as_usize()).product();
        let mut buf = vec![0f32; n];
        td.mpsndarray().readBytes_strideBytes(NonNull::new(buf.as_mut_ptr() as *mut c_void).unwrap(), std::ptr::null_mut());
        buf
    }
}

/// A graph compiled for one fixed feed shape ([`Graph::compile_native`]).
pub struct Executable {
    exe: Retained<MPSGraphExecutable>,
    shape: Vec<isize>,
    ty: MPSDataType,
    outputs: usize,
    /// Input buffers not in use by a run, made as runs need them: one when
    /// runs wait for each other, one per run in flight otherwise.
    inputs: std::sync::Arc<std::sync::Mutex<Vec<Input>>>,
}

type Buffer = Retained<ProtocolObject<dyn MTLBuffer>>;

/// Objective-C objects handed to one other thread that alone uses them.
pub struct Lent<T>(T);
unsafe impl<T> Send for Lent<T> {}

impl Executable {
    /// Run this executable once on zeros on a thread of its own, so that
    /// what a first run sets up (MPSGraph specialising the program, Metal
    /// creating its pipelines) happens while the caller does other work,
    /// such as decoding the first photo. Nothing else may run this graph
    /// until the returned thread has been joined.
    pub fn warm_up(&self, g: &Graph) -> std::thread::JoinHandle<()> {
        let lent = Lent((self.exe.clone(), g.queue.clone(), g.dev.clone(), self.shape.clone(), self.ty));
        std::thread::spawn(move || {
            let lent = lent;
            let (exe, queue, dev, shape, ty) = &lent.0;
            let width = if *ty == MPSDataType::Float16 { 2 } else { 4 };
            let len = shape.iter().product::<isize>() as usize * width;
            autoreleasepool(|_| unsafe {
                let input = MPSGraphTensorData::initWithDevice_data_shape_dataType(MPSGraphTensorData::alloc(), dev, &NSData::with_bytes(&vec![0u8; len]), &ints(shape), *ty);
                let inputs = NSArray::from_retained_slice(&[input]);
                exe.runWithMTLCommandQueue_inputsArray_resultsArray_executionDescriptor(queue, &inputs, None, None);
            });
        })
    }

    /// Write this executable as an MPSGraph package (a directory) at `path`.
    /// The package holds the compiled program and its constants (the
    /// weights), so loading it needs neither the weights file nor the graph.
    pub fn save(&self, path: &std::path::Path) {
        autoreleasepool(|_| unsafe {
            let url = objc2_foundation::NSURL::fileURLWithPath(&objc2_foundation::NSString::from_str(&path.to_string_lossy()));
            let desc = objc2_metal_performance_shaders_graph::MPSGraphExecutableSerializationDescriptor::new();
            self.exe.serializeToMPSGraphPackageAtURL_descriptor(&url, Some(&desc));
        })
    }

    /// Load a package written by [`Executable::save`].
    pub fn load(path: &std::path::Path, shape: &[isize], prec: Precision, outputs: usize) -> Self {
        autoreleasepool(|_| unsafe {
            let url = objc2_foundation::NSURL::fileURLWithPath(&objc2_foundation::NSString::from_str(&path.to_string_lossy()));
            let desc = MPSGraphCompilationDescriptor::new();
            let exe = MPSGraphExecutable::initWithMPSGraphPackageAtURL_compilationDescriptor(MPSGraphExecutable::alloc(), &url, Some(&desc));
            Executable { exe, shape: shape.to_vec(), ty: prec.mps(), outputs, inputs: Default::default() }
        })
    }

    /// The feed shape this executable was compiled for.
    pub fn shape(&self) -> &[isize] {
        &self.shape
    }

    /// The batch size (first dimension of the feed) it was compiled for.
    pub fn batch(&self) -> usize {
        self.shape[0] as usize
    }
}
