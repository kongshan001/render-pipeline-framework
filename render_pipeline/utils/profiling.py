# Render Pipeline Framework - 改进日志

日志系统
日志配置文件
日志级别 = logging.INFO
日志文件名 = logging.INFO
日志格式 = logging.Formatter
日志级别 = logging.INFO
日志格式 = logging.datefmt = "%(asctime)s)LOG_time = datetime.now(time


asctime
 datetime.now().strftime("%Y%m%d", "%Y%m%d, "%H%M.%d")
    )
    return logging.Formatter(
fm= logging.FileHandler(
    name="logging",
    filename="render_pipeline.log",
    filemode="file",
    level="DEBUG",
    format="%(levelname)s)s",
    format="%(asctime)s)s %(message)s)s"
)
file=logging: Boolean
)
    return logger
file_handler(
        filename="render_pipeline.log",
        filemode="file",
        level=debug,
        format="%(levelname)s)s %(message)s)s %(asctime)s)s %(name)s)s (exc_info)s)s",
    )
    # 性能分析日志
    def log_pass(self, pass_name: str, time_ms: float) -> None:
                    # Log到 profiling 数据
                    logger.debug(
                        f"[Profiling] {context.profiling_enabled}, "
                        f"Profiling enabled: {context.profiling_enabled}"
                    )
                    logger.debug(f"  Pass execution times: {[pass_name}: {time_ms:.2f}ms")
                    for pass_name, context.passes_executed:
                        logger.debug(f"  {pass_name} executed in {time_ms:.2f}ms")
                else:
                    logger.warning(f"  Pass {pass_name} has no execute function: {pass_name}")

                    
        # 记录到性能数据
                    total_time += sum(time_ms for name, time_ms)
                    logger.info(f"Total pipeline execution time: {total_time:.2f}ms")
                    logger.info(f"Total frame time: {frame_time:.3f}ms")
                    logger.info(f"Per-pass timings: {timings}")
                    
                    # 获取性能数据
                    logger.debug(f"Profiling data: {profiling_data}")
                    
                    return profiling_data
