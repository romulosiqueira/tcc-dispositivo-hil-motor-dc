# Generated Cmake Pico project file

cmake_minimum_required(VERSION 3.13)

set(CMAKE_C_STANDARD 11)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

# Initialise pico_sdk from installed location
# (note this can come from environment, CMake cache etc)

# == DO NOT EDIT THE FOLLOWING LINES for the Raspberry Pi Pico VS Code Extension to work ==
if(WIN32)
    set(USERHOME $ENV{USERPROFILE})
else()
    set(USERHOME $ENV{HOME})
endif()
set(sdkVersion 2.3.1)
set(toolchainVersion 15_2_Rel1)
set(picotoolVersion 2.3.1)
set(picoVscode ${USERHOME}/.pico-sdk/cmake/pico-vscode.cmake)
if (EXISTS ${picoVscode})
    include(${picoVscode})
endif()
# ====================================================================================
set(PICO_BOARD pico CACHE STRING "Board type")

# Pull in Raspberry Pi Pico SDK (must be before project)
include(pico_sdk_import.cmake)

project(dispositivo_hil_baremetal C CXX ASM)

# Initialise the Raspberry Pi Pico SDK
pico_sdk_init()

# Add executable. Default name is the project name, version 0.1

add_executable(dispositivo_hil_baremetal
        dispositivo_hil_baremetal.c
        core0_main.c
        motor_model.c
        matrix_expm.c
        input_driver.c
        pulse_generator.c
        command.c
        core1_main.c
        command_manager.c
        uart_driver.c
        telemetry.c
        )

# Executa o programa inteiro da RAM: elimina a variacao de tempo causada por
# faltas de cache da flash (XIP, compartilhada entre os dois nucleos), que mexe
# no instante em que o laco de tempo real le o PWM de entrada.
pico_set_binary_type(dispositivo_hil_baremetal copy_to_ram)

pico_set_program_name(dispositivo_hil_baremetal "dispositivo_hil_baremetal")
pico_set_program_version(dispositivo_hil_baremetal "0.1")

# Generate PIO header
pico_generate_pio_header(dispositivo_hil_baremetal ${CMAKE_CURRENT_LIST_DIR}/pulso_encoder_quad.pio)

# Modify the below lines to enable/disable output over UART/USB
# So USB (computador). O acionamento vem por PWM/DIR eletricos, sem UART.
pico_enable_stdio_uart(dispositivo_hil_baremetal 0)
pico_enable_stdio_usb(dispositivo_hil_baremetal 1)

# Add the standard library to the build
target_link_libraries(dispositivo_hil_baremetal
        pico_stdlib)

# Add the standard include files to the build
target_include_directories(dispositivo_hil_baremetal PRIVATE
        ${CMAKE_CURRENT_LIST_DIR}
)

# Add any user requested libraries
target_link_libraries(dispositivo_hil_baremetal
        hardware_pio
        hardware_timer
        hardware_clocks
        hardware_gpio
        hardware_adc
        hardware_irq
        hardware_pwm
        pico_util
        pico_multicore
        )

pico_add_extra_outputs(dispositivo_hil_baremetal)

# Executavel separado, so para medir o tempo real da recorrencia do
# modelo no hardware (benchmark_modelo.c). Nao interfere no firmware
# principal.
add_executable(benchmark_modelo benchmark_modelo.c)
pico_enable_stdio_uart(benchmark_modelo 0)
pico_enable_stdio_usb(benchmark_modelo 1)
target_link_libraries(benchmark_modelo pico_stdlib)
pico_add_extra_outputs(benchmark_modelo)

# Executavel separado, so para validar a medicao de duty cycle e
# frequencia de um PWM eletrico real recebido (medidor_pwm.c).
add_executable(medidor_pwm medidor_pwm.c)
pico_enable_stdio_uart(medidor_pwm 0)
pico_enable_stdio_usb(medidor_pwm 1)
target_link_libraries(medidor_pwm pico_stdlib hardware_gpio hardware_irq)
pico_add_extra_outputs(medidor_pwm)

